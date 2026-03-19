# about\_dxlib\_font

These tools are made by me for learning and extract-rebuild the DXLib **.dft** game font files. For now I only tested in my Psvita game **Konosuba: Attack of the Destroyer** (PCSG01093) localization project, and they should support both V1 and V0 version DFT files.

这些工具是我用于学习和拆解制作 DXLib 的专用游戏字库 **.dft** 文件。目前仅在我的Psvita游戏 **Konosuba: Attack of the Destroyer** (PCSG01093) 汉化项目中进行测试，理应可以支持V1和V0版本的DFT文件。

## File struct

The DFT file struct is roughly as follows：

DFT文件的结构大致如下:

```
Magic: FNTF

- FONTDATAFILEHEADER Data
 --- DXLib-Lz77 compress part ---
 - FONTDATAFILEPRESSHEADER Data
  - FONTBASEINFO Data
 - chara-nums * FONTDATAFILECHARADATA
 ------ compress part end ------
- n * Glyphs-Data-block (some are pressed)
```

For more details of data struct, please refer to [struct.txt](struct.txt).

具体的数据结构可以查看[struct.txt](struct.txt)。

## Usage

- The tool [dft_extract.py](dft_extract.py) can be used to read and parse all information from the DFT file, and extract all glyph data to save as PNG images.

    脚本 [dft_extract.py](dft_extract.py) 可用于读取解析dft文件中的所有信息, 并解压其中的字形数据保存为png字形图。

    ```
    DFT(DXLib Font) extract tool, support DFT v0 and v1

    usage: dft_extract.py [-h] input_dft output_path

    positional arguments:
    input_dft    dft file path
    output_path  glyphs output path
    options:
    -h, --help   show this help message and exit
    ```

- If you need to create a new DFT file, you can directly use the **CreateDXFontData** tool provided by DXLib (you can download it in [here](https://dxlib.xsrv.jp/dxdload.html), such as the Windows version [download link](https://dxlib.xsrv.jp/DxLib/DxLib_GCC3_24f.zip)).

    如果需要制作新的DFT文件，可以直接使用DXLib提供的**CreateDXFontData**工具 (你可以在[这里](https://dxlib.xsrv.jp/dxdload.html)下载，如Windows版本的[下载链接](https://dxlib.xsrv.jp/DxLib/DxLib_GCC3_24f.zip))。

    However, currently available versions of DXLib are V3.24(or newer), with the **CreateDXFontData** tool in it can only generate V1 version DFT font file. The **FONTBASEINFO** structure in V1 DFT files differs slightly from that in V0, making them incompatible with older versions of DXLib games (such as those on the Psvita platform). So I made [dft_v1_to_v0.py](dft_v1_to_v0.py) to convert V1 version DFT files to V0.

    但现在能下载的DXLib都是V3.24(及以上)的版本，其中的**CreateDXFontData**只能制作V1版本的DFT字库，而V1版本DFT文件的**FONTBASEINFO**结构和V0版本有些许不同，不能直接用于较旧版本的DXLib游戏(如Psvita平台上的游戏)，于是我制作了 [dft_v1_to_v0.py](dft_v1_to_v0.py) 可以用于转换V1版本DFT文件为V0版本。

    ```
    Dxlib Font dft v1 to v0 convert tool

    usage: dft_v1_to_v0.py [-h] input_dft output_path

    positional arguments:
    input_dft    version 1 dft file path
    output_path  version 0 dft file output path
    options:
    -h, --help   show this help message and exit
    ```

Lack of 4bpp and 1bpp DFT files for testing, **dft_extract.py** might have few bugs while extracting those glyphs data. Please report ISSUE and share your dft samples if you find any.

由于缺少4bpp和1bpp的DFT游戏文件进行详细测试，**dft_extract.py**在解压导出这类型的字形图时可能会发生bugs，如果你在使用过程中发生了问题、欢迎提交ISSUE并分享你的DFT文件以供于测试。

## Reference

- DXLib official: https://dxlib.xsrv.jp/
- Mirror archives which contain Psvita-related codes:
  - [yumetodo's Archive](https://github.com/yumetodo/DxLib)
  - [darknesswind's V3.11 fork Archive](https://github.com/darknesswind/DxLib)
- Also find a special project about DXA-Extract: [Wolf_RPG_Decompyler](https://github.com/Daviid-P/Wolf_RPG_Decompyler)
