import os
import struct
import argparse

from dft_struct import FontDataFileHeader, FontDataFilePressHeader
from lib_dxa import dxa_decode, dxa_encode

"""Dxlib Font dft v1 to v0 convert tool"""

os.chdir(os.path.dirname(__file__))

parser = argparse.ArgumentParser(description="Dxlib Font dft v1 to v0 convert tool")
parser.add_argument('input_dft', help='version 1 dft file path')
parser.add_argument('output_path', help='version 0 dft file output path')
args = parser.parse_args()

dftv1_path = args.input_dft
assert os.path.exists(dftv1_path), f"DFT v1 File {dftv1_path} not exists"
dftv0_output_path = args.output_path
dft_v1_file = open(dftv1_path, "rb")

# 读取基本信息
font_header = FontDataFileHeader.read(dft_v1_file.read(24))  # 头部信息
assert font_header.version==1, f"The DFT Version is v{font_header.version}, Not v1"
press_size, press_header_size = dxa_decode(dft_v1_file.read(9))
dft_v1_file.seek(dft_v1_file.tell()-9)
decompress_data = bytearray(press_header_size)
compress_data = dft_v1_file.read(9+press_size)  # 压缩信息块
output_size = dxa_decode(compress_data, decompress_data)
decompress_data = bytes(decompress_data)
font_header.press = FontDataFilePressHeader.read(
    decompress_data[:324+64], 64, font_header.version)
press_chara_infos = bytes(decompress_data)[324+64:]  # 字符信息块

# 将字库基本信息缩减成v0结构
press_header_data = font_header.press.font_name.encode("utf-16le")
press_header_data += b'\x00' * (256-len(press_header_data))
base_info_v1 = font_header.press.base_info
base_info_data = struct.pack("<HHHHBsHHH4s",
                             base_info_v1.font_thickness,
                             base_info_v1.font_size,
                             base_info_v1.font_height,
                             base_info_v1.font_add_height,
                             base_info_v1.italic,
                             base_info_v1.padding1,
                             base_info_v1.max_width,
                             base_info_v1.char_set,
                             base_info_v1.char_code_format,
                             base_info_v1.padding2*2)
press_header_data += base_info_data
press_header_data += struct.pack("<B3s64s", font_header.press.image_bit_depth,
                                 font_header.press.padding1, font_header.press.padding2)
# 压缩新的字库基本信息
new_press_data = bytearray()
new_press_data, press_size = dxa_encode(press_header_data+press_chara_infos)
assert press_size==len(new_press_data)
new_press_data = bytes(new_press_data)

# 创建新v0字库
new_header_data = struct.pack("<4sH2sIIII", font_header.magic,
                              0, font_header.padding,
                              24+press_size, font_header.max_image_bytes,
                              font_header.chara_num, font_header.chara_ex_num)
glyphs_data = dft_v1_file.read()
with open(dftv0_output_path, "wb") as f:
    f.write(new_header_data)
    f.write(new_press_data)
    f.write(glyphs_data)

print(f"Saved rebuild v0 DFT to {os.path.abspath(dftv0_output_path)}")

dft_v1_file.close()
