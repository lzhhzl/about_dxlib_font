import os
os.chdir(os.path.dirname(__file__))
import time
from dft_lib_dxa import dxa_encode
unp_path = r"dft_bin\0x8abf.bin"
p_path = r"dft_bin\0x8abf_p.bin"
with open(unp_path, "rb") as f:
    unp_bin = f.read()
with open(p_path, "rb") as f:
    p_bin = f.read()
print(f"encode start time: {time.time()}")
test_bin, encode_size = dxa_encode(unp_bin)
print(f"encode end time: {time.time()}")
with open(r"test_dft", "wb") as f:
    f.write(test_bin)
print(f"compare result: {p_bin == test_bin}, encode size: {encode_size}")
