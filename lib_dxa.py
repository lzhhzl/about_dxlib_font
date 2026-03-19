import struct
from collections import Counter

# 常量定义
MIN_COMPRESS = 4  # 最小可压缩字节数
MAX_SEARCHLISTNUM = 64  # 列表中查找最大匹配长度的最大搜索数量
MAX_SUBLISTNUM = 65536  # 减少压缩时间的哈希表子列表最大数量
MAX_COPYSIZE = (0x1fff + MIN_COMPRESS)  # 从引用地址复制出来的最大大小（压缩码可表示的最大复制大小+最小压缩字节数 = 8195字节）
MAX_ADDRESSLISTNUM = (1024 * 1024 * 1)  # 滑动窗口最大大小 = 1MB
MAX_POSITION = (1 << 24)  # 最大引用距离 = 16MB


def dxa_decode(src_data: bytes|bytearray, dest_data: bytearray=None):
    """
    解压DXA格式的压缩数据
    :param src_data: 压缩的数据(bytes或bytearray)
    :param dest_data: 解压后的数据缓冲区(bytearray), 为None则返回压缩数据实际大小和解压后的数据大小
    :return: 解压后的数据大小(int)
    """

    def _memcpy(buffer1: bytearray, buffer2: bytes|bytearray,
                dest_i: int, src_i: int, size: int):
        if size == 0:
            return
        # 内存重叠情况，需要从后往前拷贝
        for i in range(size - 1, -1, -1):
            if dest_i+i < len(buffer1) and src_i+i >= 0:
                buffer1[dest_i+i] = buffer2[src_i+i]

    # 解析头部信息
    dest_size = struct.unpack('<I', src_data[0:4])[0]  # 解压后数据大小
    src_size = struct.unpack('<I', src_data[4:8])[0] - 9  # 压缩数据大小
    key_code = src_data[8]  # 关键码(密钥码)
    
    # 如果没有输出对象，只返回大小信息
    if dest_data is None:
        return src_size, dest_size
    
    # 确保目标缓冲区足够大
    if len(dest_data) < dest_size:
        raise ValueError("目标缓冲区大小不足")
    
    # 指针初始化
    sp = 9  # 源数据指针，跳过头部
    dp = 0  # 目标数据指针
    # 解压开始
    while src_size:
        # 检查是否为关键码
        if src_data[sp] != key_code:
            # 非压缩数据，直接复制输出
            dest_data[dp] = src_data[sp]
            dp += 1
            sp += 1
            src_size -= 1
            continue
        
        # 如果是连续的关键码，则输出关键码本身
        if src_data[sp + 1] == key_code:
            dest_data[dp] = key_code
            dp += 1
            sp += 2
            src_size -= 2
            continue
        
        # 获取压缩数据第一个字节
        code = src_data[sp + 1]
        
        # 如果code值大于关键码，需要减1（因为压缩时为避免与关键码相冲突加了1）
        if code > key_code:
            code -= 1
        
        sp += 2
        src_size -= 2
        
        # 获取长度
        conbo = (code >> 3)
        if code & (1 << 2):
            conbo |= src_data[sp] << 5
            sp += 1
            src_size -= 1
        conbo += MIN_COMPRESS  # 加上最小压缩字节数
        
        # 获取索引大小和相对地址
        index_size = code & 0x3
        index = 0
        
        if index_size == 0:
            index = src_data[sp]
            sp += 1
            src_size -= 1
        elif index_size == 1:
            index, = struct.unpack('<H', src_data[sp:sp+2])
            sp += 2
            src_size -= 2
        elif index_size == 2:
            # 3字节的索引值
            index = struct.unpack('<H', src_data[sp:sp+2])[0] | (src_data[sp+2] << 16)
            sp += 3
            src_size -= 3
        
        index += 1  # 在压缩时减了1，现在加回1
        
        # 执行解压操作（复制先前的数据）
        if index < conbo:
            num = index
            while conbo > num:
                # 复制数据
                _memcpy(dest_data, dest_data, dp, dp - num, num)
                dp += num
                conbo -= num
                num += num
            if conbo != 0:
                _memcpy(dest_data, dest_data, dp, dp - num, conbo)
                dp += conbo
        else:
            # 直接复制指定长度的数据
            _memcpy(dest_data, dest_data, dp, dp - index, conbo)
            dp += conbo
    
    return dest_size


# LZ_LIST 结构体模拟类, 用于缩短压缩时间的链表
class LZList:
    __slots__ = ('next', 'prev', 'address')
    def __init__(self):
        self.next = None
        self.prev = None
        self.address = 0xffffffff


def dxa_encode(src: bytes|bytearray, dest: bytearray = None,
               out_status: bool = True, max_press: bool = False):
    """
    DXLib-LZ77 压缩
    :param src: 源数据(bytes或bytearray)
    :param dest: 目标缓冲区(bytearray)
    :param out_status: 是否显示进度
    :param max_press: 是否使用最大压缩
    :return: 压缩后的数据(bytes)和压缩数据的实际大小(int)
    """
    src_size = len(src)
    if src_size == 0:
        return b''
    src_mv = memoryview(src)

    # 搜索最大匹配长度列表的最大数量值
    searchlistnum = 0xffffffff if max_press else MAX_SEARCHLISTNUM

    # 确定子列表的大小(sublistmaxnum)
    if src_size < 100 * 1024:
        sublistmaxnum = 1
    elif src_size < 3 * 1024 * 1024:
        sublistmaxnum = MAX_SUBLISTNUM // 3
    else:
        sublistmaxnum = MAX_SUBLISTNUM

    # 确定链表的大小(maxlistnum)
    maxlistnum = MAX_ADDRESSLISTNUM
    if maxlistnum > src_size:
        while (maxlistnum >> 1) > 0x100 and (maxlistnum >> 1) > src_size:
            maxlistnum >>= 1
    maxlistnummask = maxlistnum - 1

    # 初始化链表数据结构
    usesublistflagtable = bytearray(65536)  # 使用子表的标记区域，code->是否有子表 (u8 * 65536)
    listfirsttable = [LZList() for _ in range(65536)]  # 主链表中的头对象区域，code->链表头 (void* * 65536)
    sublistbuf = [[LZList() for _ in range(256)]
                  for _ in range(sublistmaxnum)]  # 子表区域，[sublistnum, subcode]->子表头 (void* * 256 * sublistmaxnum)
    listbuf = [LZList() for _ in range(maxlistnum)]  # 主链表节点池

    # 查找压缩源数据中出现频率最低的字节作为关键码 keycode
    freq_cnt = Counter(src)
    keycode = min(range(256), key=lambda i: (freq_cnt[i],-i))  # 元组比较使得结果强制取在相同最小值但最大i

    if dest is None:
        dest = bytearray()
    # 记录待压缩的源数据大小(4字节)
    dest.extend(struct.pack('<I', src_size))
    # 记录关键码
    dest.extend(struct.pack('<IB', 0, keycode))
    
    # 压缩处理
    srcaddress = 0
    dstsize = 0
    listaddp = 0
    sublistnum = 0
    nextprintaddress = 1024 * 100
    
    if out_status:
        print(" 压缩 Compressing     ", end="", flush=True)
    
    while srcaddress < src_size:
        # 剩余数据大小小于等于最小压缩大小时，则不进行压缩处理
        if srcaddress + MIN_COMPRESS >= src_size:
            # 如果是关键码则连续两次输出关键码
            if src[srcaddress] == keycode:
                dest.extend([keycode, keycode])
                dstsize += 2
            else:
                dest.append(src[srcaddress])
                dstsize += 1
            srcaddress += 1
            continue
        
        # 获取链表
        # 一级寻址：计算2字节code  TODO: 可能要处理边界情况吗？
        code = src[srcaddress] | (src[srcaddress + 1] << 8)  # 获取code(前2字节)
        
        # 二级寻址：获取子列表索引
        list_head = listfirsttable[code]
        if usesublistflagtable[code] == 1:
            subcode = src[srcaddress + 2]  # 如果越界可用: if srcaddress + 2 < src_size else 0
            list_head = list_head.next[subcode]
        elif sublistnum < sublistmaxnum:
            # 启用子表：分配新子list
            list_head.next = sublistbuf[sublistnum]
            subcode = src[srcaddress + 2]  # 如果越界可用: if srcaddress + 2 < src_size else 0
            list_head = list_head.next[subcode]
            usesublistflagtable[code] = 1
            sublistnum += 1
        
        # 搜索最长匹配
        maxconbo = -1
        maxaddress = -1
        maxbonus = -1
        
        # 查找匹配长度最长的code
        m = 0
        temp_list = list_head.next
        while (m < searchlistnum
               and temp_list is not None):
            address = srcaddress - temp_list.address
            if address >= MAX_POSITION:
                # 删除过期节点
                if temp_list.prev:
                    temp_list.prev.next = temp_list.next
                if temp_list.next:
                    temp_list.next.prev = temp_list.prev
                temp_list.address = 0xFFFFFFFF
                temp_list = temp_list.next
                m += 1
                continue
            
            # 计算匹配长度
            sp2 = srcaddress - address
            sp1 = srcaddress
            if srcaddress + MAX_COPYSIZE < src_size:
                # 优化的4字节比较
                conbo = MAX_COPYSIZE // 4
                while (conbo and 
                       src_mv[sp2:sp2+4] == src_mv[sp1:sp1+4]):
                        # src[sp2:sp2+4] == src[sp1:sp1+4]):
                    sp2 += 4
                    sp1 += 4
                    conbo -= 1
                conbo = MAX_COPYSIZE - ( MAX_COPYSIZE // 4 - conbo ) * 4
                # 剩余逐字节比较
                while (conbo and
                       src_mv[sp2] == src_mv[sp1]):
                    #    src[sp2] == src[sp1]):
                    sp2 += 1
                    sp1 += 1
                    conbo -= 1
                conbo = MAX_COPYSIZE - conbo
            else:
                # 简单比较
                conbo = 0
                while (conbo < MAX_COPYSIZE and 
                        conbo + srcaddress < src_size and
                        src_mv[srcaddress + conbo - address] == src_mv[srcaddress + conbo]):
                    conbo += 1
            
            if conbo >= 4:
                conbosize = 0 if (conbo - MIN_COMPRESS) < 0x20 else 1
                addresssize = 0 if address < 0x100 else (1 if address < 0x10000 else 2)
                bonus = conbo - (3 + conbosize + addresssize)
                
                if bonus > maxbonus:
                    maxconbo = conbo
                    maxaddress = address
                    maxaddresssize = addresssize
                    maxconbosize = conbosize
                    maxbonus = bonus
            
            temp_list = temp_list.next
            m += 1
        
        # 添加到链表
        newlist = listbuf[listaddp]
        if newlist.address != 0xffffffff:
            if newlist.prev:
                newlist.prev.next = newlist.next
            if newlist.next:
                newlist.next.prev = newlist.prev
            newlist.address = 0xffffffff
            
        newlist.address = srcaddress
        newlist.prev = list_head
        newlist.next = list_head.next
        if list_head.next is not None:
            list_head.next.prev = newlist
        list_head.next = newlist
        listaddp = (listaddp + 1) & maxlistnummask
        
        # 如果code无匹配，输出为未压缩原始字节
        if maxconbo == -1:
            # 无匹配，如果是关键码则连续两次输出关键码
            byte = src[srcaddress]
            if byte == keycode:
                dest.extend([keycode, keycode])
                dstsize += 2
            else:
                dest.append(byte)
                dstsize += 1
            srcaddress += 1
        else:
            # 如果找到，输出找到的位置和长度
            # 先输出关键码
            dest.append(keycode)
            
            # 输出的压缩连续长度最小是MIN_COMPRESS，压缩时先输出-min_compress后的连续长度
            maxconbo -= MIN_COMPRESS
            
            # 输出控制字节(连续长度的低0-4位 和 连续长度及相对地址的所需位长)
            control_bytes = ((maxconbo & 0x1f) << 3) | (maxconbosize << 2) | maxaddresssize
            # 为避免 控制字节 刚好等于 关键码 时被误判成连续的未压缩数据 (在解码时连续两个关键码表示原始关键码)
            # 如果计算出来的控制字节值大于等于关键码，就把它加一
            if control_bytes >= keycode:
                control_bytes += 1
            dest.append(control_bytes)
            
            # 连续长度的5-12位作为额外长度字节输出
            if maxconbosize == 1:
                dest.append((maxconbo >> 5) & 0xff)
            # maxconbo 后续有用, 要加回 MIN_COMPRESS
            maxconbo += MIN_COMPRESS
            
            # 调整地址，输出的相对地址插入0 (当前地址-1), 所以输出 -1 后的地址
            maxaddress -= 1
            
            # 输出相对地址
            dest.append(maxaddress & 0xff)
            if maxaddresssize > 0:
                dest.append((maxaddress >> 8) & 0xff)
                if maxaddresssize == 2:
                    dest.append((maxaddress >> 16) & 0xff)
            
            # 记录输出长度的增加
            dstsize += 3 + maxaddresssize + maxconbosize
            
            # 更新信息到链表
            if srcaddress + maxconbo < src_size:
                sp2 = srcaddress + 1
                j = 1
                while (j < maxconbo and sp2+2 < src_size):
                    inner_code = src[sp2] | (src[sp2 + 1] << 8)
                    inner_list_head = listfirsttable[inner_code]
                    if usesublistflagtable[inner_code] == 1:
                        inner_subcode = src[sp2 + 2]
                        inner_list_head = inner_list_head.next[inner_subcode]
                    elif sublistnum < sublistmaxnum:
                        inner_list_head.next = sublistbuf[sublistnum]
                        inner_subcode = src[sp2 + 2]
                        inner_list_head = inner_list_head.next[inner_subcode]
                        usesublistflagtable[inner_code] = 1
                        sublistnum += 1
                    
                    newlist = listbuf[listaddp]
                    if newlist.address != 0xffffffff:
                        if newlist.prev:
                            newlist.prev.next = newlist.next
                        if newlist.next:
                            newlist.next.prev = newlist.prev
                        newlist.address = 0xffffffff
                    newlist.address = srcaddress + j
                    newlist.prev = inner_list_head
                    newlist.next = inner_list_head.next
                    if inner_list_head.next is not None:
                        inner_list_head.next.prev = newlist
                    inner_list_head.next = newlist
                    listaddp = (listaddp + 1) & maxlistnummask

                    j += 1
                    sp2 += 1

            srcaddress += maxconbo
        
        # 进度显示
        if nextprintaddress < srcaddress:
            nextprintaddress = srcaddress + 100 * 1024
            if out_status:
                progress = (srcaddress * 100) // src_size
                print(f"\b\b\b\b{progress:3d}%", end="", flush=True)
    
    if out_status:
        print("\b\b\b\b100%")
    
    # 记录压缩后数据大小
    if len(dest) < 9: raise Exception("压缩数据过小")
    struct.pack_into('<I', dest, 4, dstsize + 9)
    
    return bytes(dest), dstsize + 9
