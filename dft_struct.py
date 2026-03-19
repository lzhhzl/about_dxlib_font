import struct
from dataclasses import dataclass

# 字体图像灰度位数
DX_FONTIMAGE_BIT_1 = 0
DX_FONTIMAGE_BIT_4 = 1
DX_FONTIMAGE_BIT_8 = 2
# 字体原始图像数据类型
DX_FONT_SRCIMAGETYPE_1BIT = 0
DX_FONT_SRCIMAGETYPE_4BIT_MAX15 = 4
DX_FONT_SRCIMAGETYPE_8BIT_MAX255 = 8


'''
字体基本信息
struct FONTBASEINFO-V0
{
	WORD 2					FontThickness ;		// 字体粗细
	WORD 2					FontSize ;			// 绘制的字体大小
	WORD 2					FontHeight ;		// 绘制的字体的最大高度
	WORD 2					FontAddHeight ;		// 为调整尺寸而增加的高度
	BYTE 1					Italic ;			// 是否斜体 (TRUE:斜体 FALSE:非斜体)
	BYTE 1					Padding ;
	WORD 2					MaxWidth ;			// 字体最大宽度
	WORD 2					CharSet ;			// 字符集
	WORD 2					CharCodeFormat ;	// 字符编码格式 (0xffff 没有特别说明)
	DWORD 4					Padding2 ;
} 总计: 20字节
'''
@dataclass
class FontBaseInfo_v0:
    font_thickness: int
    font_size: int
    font_height: int
    font_add_height: int
    italic: bool
    padding1: bytes
    max_width: int
    char_set: int
    char_code_format: int
    padding2: bytes


'''
字体基本信息
struct FONTBASEINFO-V1
{
	WORD 2					FontThickness ;		// 字体粗细
	WORD 2					FontSize ;			// 绘制的字体大小
	WORD 2					FontHeight ;		// 绘制的字体的最大高度
	WORD 2					FontAddHeight ;		// 为调整尺寸而增加的高度
	BYTE 1					Italic ;			// 是否斜体 (TRUE:斜体 FALSE:非斜体)
	BYTE 1					Padding ;
	WORD 2					MaxWidth ;			// 字体最大宽度
	WORD 2					CharSet ;			// 字符集
	WORD 2					CharCodeFormat ;	// Code Page
    WORD 2					Ascent ;	        // 从字形基线到顶部的高度
	WORD 2					Padding2 ;
	DWORD 4					KerningPairNum ;    // 字间距调整对的数量
	DWORD[10] 40			Padding3[ 10 ] ;
} 总计: 64字节
'''
@dataclass
class FontBaseInfo_v1:
    font_thickness: int
    font_size: int
    font_height: int
    font_add_height: int
    italic: bool
    padding1: bytes
    max_width: int
    char_set: int
    char_code_format: int
    ascent: int
    padding2: bytes
    kerning_pair_num: int
    padding3: bytes


'''
字体文件头部信息中的压缩部分
struct FONTDATAFILEPRESSHEADER
{
	WORD[128] 256			FontName[ 128 ] ;	// 字体名称 (UTF-16LE)
	FONTBASEINFO			BaseInfo ;			// 基本信息
	BYTE 1					ImageBitDepth ;		// 图像位深度( DX_FONTIMAGE_BIT_1 等 )
	BYTE[3]					Padding[ 3 ] ;
	DWORD[16] 64			Padding2[ 16 ] ;
} 解压后总计: v0-344字节, v1-388字节
'''
@dataclass
class FontDataFilePressHeader:
    font_name: str
    base_info: FontBaseInfo_v0|FontBaseInfo_v1
    image_bit_depth: int
    padding1: bytes
    padding2: bytes

    @classmethod
    def read(cls, data: bytes, info_size: int, version: int = 0):
        font_name = data[:256].decode("utf-16le").replace("\x00", "")
        move_index = 256 + info_size
        if version == 1:
            base_info = FontBaseInfo_v1(*struct.unpack("<HHHHBsHHHH2sI40s", data[256:move_index]))
        else:  # version 0
            base_info = FontBaseInfo_v0(*struct.unpack("<HHHHBsHHH4s", data[256:move_index]))
        image_bit_depth, padding1, padding2 = struct.unpack("<B3s64s", data[move_index:])
        # padding1 data[move_index+1:move_index+1+3], padding2 data[move_index+1+3:]
        return cls(font_name, base_info, image_bit_depth, padding1, padding2)


'''
字体文件头部信息
struct FONTDATAFILEHEADER
{
	BYTE[4]					Magic[ 4 ] ;		// FNTF
	WORD 2					Version ;			// 版本号
	WORD 2					Padding ;
	DWORD 4					ImageAddress ;		// 图像数据的起始偏移位
	DWORD 4					MaxImageBytes ;		// 图像数据的最大大小
	DWORD 4					CharaNum ;			// 字符信息数
	DWORD 4					CharaExNum ;		// 字符信息中字符编码大于0x10000的字符数
	FONTDATAFILEPRESSHEADER	Press ;				// 头部信息中的压缩部分
} 解压后总计: v0-368字节 v1-412字节
Press部分和CharaNum个FONTDATAFILECHARADATA数据一并压缩
'''
@dataclass
class FontDataFileHeader:
    magic: bytes
    version: int
    padding: bytes
    image_address: int
    max_image_bytes: int
    chara_num: int
    chara_ex_num: int
    press: FontDataFilePressHeader

    @classmethod
    def read(cls, data: bytes):
        magic = data[:4]
        assert magic == b"FNTF"
        version, padding, mage_address,\
            max_image_bytes, chara_num, chara_ex_num = struct.unpack("<H2sIIII", data[4:])
        return cls(magic, version, padding, mage_address,
                   max_image_bytes, chara_num, chara_ex_num, None)


'''
字体单字符信息
struct FONTDATAFILECHARADATA
{
	DWORD 4					CodeUnicode ;		// Unicode字符编码
	BYTE 1					Press ;				// 是否压缩 (1:已压缩  0:未压缩)
	BYTE 1					Padding ;
	short 2					DrawX ;				// 绘制字符图像的X坐标
	short 2					DrawY ;				// 绘制字符图像的Y坐标
	short 2					AddX ;				// 绘制下一个字符的相对X坐标
	WORD 2					SizeX ;				// 字符的X尺寸
	WORD 2					SizeY ;				// 字符的Y尺寸
	DWORD 4					ImageAddress ;		// 图像数据存储的地址 (FONTDATAFILEHEADER.ImageAddress 表示的相对地址为0)
	DWORD 4					ImagePitch ;		// 图像数据每行的字节数
	DWORD[2] 8				Padding2[ 2 ] ;
} 总计: 32字节
'''
@dataclass
class FontDataFileCharaData:
    code_unicode: int
    press: int
    padding1: bytes
    draw_x: int
    draw_y: int
    add_x: int
    size_x: int
    size_y: int
    image_address: int
    image_pitch: int
    padding2: bytes

    @classmethod
    def read(cls, data: bytes):
        code_unicode, press, padding1, draw_x, draw_y,\
            add_x, size_x, size_y, image_address, image_pitch = struct.unpack("<IBsHHHHHII", data[:24])
        padding2 = data[24:]
        return cls(code_unicode, press, padding1,
                   draw_x, draw_y, add_x, size_x, size_y,
                   image_address, image_pitch, padding2)
