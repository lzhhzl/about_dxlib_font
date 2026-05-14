import os
import math
from PIL import Image, ImageDraw, ImageFont

"""合并游戏内特有字符为一张参考表"""

def get_chinese_font(size=14):
    """
    尝试加载系统中常见的中文字体，如果失败则返回默认字体。
    这能防止文件名是中文时显示为方框或乱码。
    """
    # 常见Windows中文字体路径
    font_paths = [
        "C:/Windows/Fonts/simhei.ttf",   # 黑体 (Windows)
        "C:/Windows/Fonts/simsun.ttc",   # 宋体 (Windows)
    ]
    
    for path in font_paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except IOError:
                continue
    else:
        # 如果都没找到，返回默认字体（可能不支持中文，但不会报错）
        try:
            return ImageFont.truetype("arial.ttf", size)
        except IOError:
            return ImageFont.load_default()

def merge_characters_to_grid(image_folder, output_path, cols=None):
    # 1. 获取所有PNG文件并排序
    files = [f for f in os.listdir(image_folder) if f.lower().endswith('.png')]
    if not files:
        print("未在文件夹中找到PNG图片")
        exit(-1)
    output_path = os.path.join(image_folder, output_path)
    
    # 文件名按十六进制值排序
    files = sorted(files, key=lambda x: int(x.replace('.png', ''), 16))
    total_count = len(files)
    print(f"找到 {total_count} 张图片。")

    # 2. 计算网格布局
    if cols is None:
        # 如果没有指定列数，尝试计算一个接近正方形的布局
        cols = math.ceil(math.sqrt(total_count))
    
    rows = math.ceil(total_count / cols)
    print(f"布局规划: {rows} 行 x {cols} 列")

    # 3. 读取第一张图获取基础尺寸 (假设所有图大小一致或相近)
    # 为了安全，我们取所有图中最大的宽和高作为单元格基准，或者固定为20x20
    # 这里我们动态计算最大尺寸以防万一
    max_char_w, max_char_h = 0, 0
    char_images = []
    
    for f in files:
        img_path = os.path.join(image_folder, f)
        try:
            img = Image.open(img_path)
            if img.mode!='L':
                img = img.convert('L') # 强制转为灰度
            w, h = img.size
            if w > max_char_w: max_char_w = w
            if h > max_char_h: max_char_h = h
            char_images.append((chr(int(f.replace('.png',''),16)), img))
        except Exception as e:
            raise Exception(f"损坏的图片 {f}: {e}")
    max_char_w = max(max_char_w,max_char_h)
    max_char_h = max(max_char_w,max_char_h)

    # 设定单元格内边距和字体大小
    padding_x = 2
    padding_y = 2
    font_size = 14
    # 字体高度估算 (通常是字号的1.2倍左右)
    font_height_est = int(font_size * 1.2)
    
    # 单个格子的总高度 = 图片高度 + 间距 + 文字高度 + 底部间距
    cell_height = max_char_h + padding_y + font_height_est + padding_y
    cell_width = max_char_w + (padding_x * 2)

    # 4. 创建背景大图 (黑底)
    total_width = cols * cell_width
    total_height = rows * cell_height
    
    # 模式 'L' 代表 8-bit 灰度 (0黑, 255白)
    background = Image.new('L', (total_width, total_height), color=0) 
    draw = ImageDraw.Draw(background)
    
    # 加载字体
    font = get_chinese_font(size=font_size)

    # 5. 开始填充格子
    for index, (filename, char_img) in enumerate(char_images):
        row = index // cols
        col = index % cols
        
        # 计算左上角坐标
        start_x = col * cell_width + padding_x
        start_y = row * cell_height + padding_y
        
        # 粘贴字符图片 (黑底白字直接粘贴即可，因为背景也是黑的)
        assert char_img.mode=='L'
            
        background.paste(char_img, (start_x, start_y))
        
        # 计算文字位置 (水平居中于图片下方)
        # 使用 textbbox 获取文字实际宽高 (Pillow 9.2.0+ 支持，旧版本用 textsize)
        try:
            bbox = draw.textbbox((0, 0), filename, font=font)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
        except AttributeError:
            # 兼容旧版本 Pillow
            text_w, text_h = draw.textsize(filename, font=font)
            
        text_x = start_x + (max_char_w - text_w) // 2
        text_y = start_y + max_char_h + padding_y
        
        # 绘制白色文字 (255)
        draw.text((text_x, text_y), filename, fill=255, font=font)

    # 6. 保存结果
    background.save(output_path)
    print(f"完成！图片已保存至: {output_path}")
    print(f"大图尺寸: {background.size}")


if __name__ == "__main__":
    os.chdir(os.path.dirname(__file__))
    # 请修改这里为你的图片文件夹路径
    IMAGE_FOLDER = r"dft_bin" 
    
    # 输出文件名
    OUTPUT_FILE = "konosuba_merged.png"
    
    # 可选：指定列数 (如果不指定，程序会自动计算)
    # 例如 76张图，如果想每行10个，就填 10
    CUSTOM_COLS = 10 

    assert os.path.exists(IMAGE_FOLDER), f"文件夹 '{IMAGE_FOLDER}' 不存在"

    # 执行合并
    merge_characters_to_grid(IMAGE_FOLDER, OUTPUT_FILE, cols=CUSTOM_COLS)