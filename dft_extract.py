import os
import json
import argparse
import numpy as np
from PIL import Image

from dft_struct import *
from lib_dxa import dxa_decode

"""Dxlib dft(DxFont) extract"""

os.chdir(os.path.dirname(__file__))

parser = argparse.ArgumentParser(description="DFT(DXLib Font) extract tool, support DFT v0 and v1")
parser.add_argument('input_dft', help='dft file path')
parser.add_argument('output_path', help='glyphs output path')
args = parser.parse_args()

dft_path = args.input_dft
assert os.path.exists(dft_path), f"DFT File {dft_path} not exists"
glyphs_output_path = args.output_path
os.makedirs(glyphs_output_path, exist_ok=True)
dft_file = open(dft_path, "rb")

# 读取基本信息
font_header = FontDataFileHeader.read(dft_file.read(24))  # 头部信息
assert font_header.version in [0,1], f"UnSupport DFT Version {font_header.version}"
not_press_header_size = dft_file.tell()
press_size, press_header_size = dxa_decode(dft_file.read(9))
# header_size = not_press_header_size + press_header_size
dft_file.seek(not_press_header_size)
decompress_data = bytearray(press_header_size)
compress_data = dft_file.read(9+press_size)  # 压缩信息块
output_size = dxa_decode(compress_data, decompress_data)
decompress_data = bytes(decompress_data)
if font_header.version == 1:
    base_info_size = 64
else:  # version 0
    base_info_size = 20
font_header.press = FontDataFilePressHeader.read(
    decompress_data[:324+base_info_size], base_info_size, font_header.version)
press_chara_infos = decompress_data[324+base_info_size:]
assert output_size == press_header_size
assert font_header.chara_num == (output_size-324-base_info_size)//32

# 记录位深度bpp
if font_header.press.image_bit_depth == DX_FONTIMAGE_BIT_1:
    font_image_type = DX_FONT_SRCIMAGETYPE_1BIT
elif font_header.press.image_bit_depth == DX_FONTIMAGE_BIT_4:
    font_image_type = DX_FONT_SRCIMAGETYPE_4BIT_MAX15
elif font_header.press.image_bit_depth == DX_FONTIMAGE_BIT_8:
    font_image_type = DX_FONT_SRCIMAGETYPE_8BIT_MAX255

# 创建字符信息表
chara_table = {}
chara_ex_array = {}
chara_ex_num = 0
for i in range(font_header.chara_num):
    chara_data = press_chara_infos[i*32: i*32+32]
    chara_info = FontDataFileCharaData.read(chara_data)
    if chara_info.code_unicode >= 0x10000:
        chara_ex_array[chara_ex_num] = chara_info
        chara_ex_num += 1
    else:
        chara_table[chara_info.code_unicode] = chara_info

# 记录dft基本信息及所有字符信息
dft_info_json = {}
dft_info_json["header"] = {
    "version": font_header.version,
    "image_address": f"{font_header.image_address}({hex(font_header.image_address)})",
    "max_image_bytes": font_header.max_image_bytes,
    "chara_num": font_header.chara_num,
    "chara_ex_num": font_header.chara_ex_num,
    "font_name": font_header.press.font_name,
    "image_bit_depth": font_header.press.image_bit_depth,
    "font_thickness": font_header.press.base_info.font_thickness,
    "font_size": font_header.press.base_info.font_size,
    "font_height": font_header.press.base_info.font_height,
    "font_add_height": font_header.press.base_info.font_add_height,
    "italic": font_header.press.base_info.italic,
    "max_width": font_header.press.base_info.max_width,
    "char_set": font_header.press.base_info.char_set,
    "char_code_format": hex(font_header.press.base_info.char_code_format),
}
if font_header.version == 1:
    dft_info_json["header"]["ascent"] = font_header.press.base_info.ascent
    dft_info_json["header"]["kerning_pair_num"] = font_header.press.base_info.kerning_pair_num
dft_info_json["charas"] = {}
for chara_unicode, chara_info in chara_table.items():
    dft_info_json["charas"][hex(chara_unicode)] = {
        "press": chara_info.press,
        "draw_x": chara_info.draw_x,
        "draw_y": chara_info.draw_y,
        "add_x": chara_info.add_x,
        "size_x": chara_info.size_x,
        "size_y": chara_info.size_y,
        "image_address": f"{chara_info.image_address}({hex(chara_info.image_address)})",
        "image_pitch": chara_info.image_pitch,
    }
dft_info_json["charas"] = dict(sorted(dft_info_json["charas"].items(), key=lambda x: int(x[0], 16)))
json.dump(dft_info_json,
          open(os.path.join(glyphs_output_path,"dft_info.json"), "w", encoding="utf-8"),
          ensure_ascii=False,
          indent=4)
print(f"DFT info saved to {os.path.join(glyphs_output_path,'dft_info.json')}")

# 提取解压并保存字形图像数据
for unicode, chara_info in chara_table.items():
    dft_file.seek(font_header.image_address+chara_info.image_address)
    if chara_info.press:
        compress_size, decompress_size = dxa_decode(dft_file.read(9))
        dft_file.seek(dft_file.tell()-9)
        glyph_data = bytearray(decompress_size)
        compress_data = dft_file.read(9+compress_size)
        output_size = dxa_decode(compress_data, glyph_data)
        assert output_size == decompress_size
        glyph_data = bytes(glyph_data)
        # with open(os.path.join(glyphs_output_path, f"{hex(unicode)}_p.bin"), "wb") as f:
        #     f.write(compress_data)
    else:
        glyph_data = dft_file.read(chara_info.size_y * chara_info.image_pitch)
    # with open(os.path.join(glyphs_output_path, f"{hex(unicode)}.bin"), "wb") as f:
    #     f.write(glyph_data)
    if glyph_data == b'': continue

    # TODO: lack of test samples, 4bpp and 1bpp may have bugs while save to 8bpp-image
    if font_image_type == DX_FONT_SRCIMAGETYPE_4BIT_MAX15:
        data_8bpp = b''
        for y in range(chara_info.size_y):
            x = 0
            for i in range(chara_info.image_pitch):
                byte_4bpp = glyph_data[chara_info.image_pitch*y+i]
                byte_high = (byte_4bpp >> 4) * 255 // 15
                byte_low = (byte_4bpp & 0x0F) * 255 // 15
                # Note: it seems like in DXLib
                # if TextureCacheFlag=TRUE, DX_FONT_SRCIMAGETYPE_4BIT_MAX15 -> DX_FONT_SRCIMAGETYPE_8BIT_MAX64
                # so (byte_high or byte_low) * 64 // 15
                # if TextureCacheFlag=FALSE, DX_FONT_SRCIMAGETYPE_4BIT_MAX15 -> DX_FONT_SRCIMAGETYPE_8BIT_MAX16
                # so (byte_high or byte_low) + 1 when index>0
                if x+2 <= chara_info.size_x:
                    data_8bpp += bytes([byte_high, byte_low])
                else:
                    data_8bpp += bytes([byte_high])
                x += 2
        glyph_data = data_8bpp
    elif font_image_type == DX_FONT_SRCIMAGETYPE_1BIT:
        array_bytes = np.frombuffer(glyph_data, dtype=np.uint8)[:,None]
        bits = np.array([128, 64, 32, 16, 8, 4, 2, 1], dtype=np.uint8)
        array_and = array_bytes & bits
        array_8bpp = ((array_and > 0) * 255).astype(np.uint8).ravel()
        glyph_data = array_8bpp.reshape([chara_info.size_y,-1])[:,:chara_info.size_x].ravel().tobytes()
    image_data = np.frombuffer(glyph_data, dtype=np.uint8).reshape([chara_info.size_y,chara_info.size_x])
    Image.fromarray(image_data).save(os.path.join(glyphs_output_path, f"{hex(unicode)}.png"))

print(f"All Glyphs saved to {glyphs_output_path}")

dft_file.close()
