# thesis_paper official guide extract

Source: https://raw.githubusercontent.com/dong2019/thesis_paper/main/exe使用说明.md

## Runtime

1. Extract and run `学位论文审查系统v2.0.exe`.
2. The program starts a local service and opens a browser.
3. The default address is `http://127.0.0.1:5001/`; an available port is selected if occupied.

## Model API configuration

The user enters:

- an HTTPS API address;
- an API key;
- a model name.

Local and private network API addresses are rejected.

## Review workflow

1. Upload or drag a `.docx` thesis, maximum 150 MB.
2. Start the review.
3. Inspect the issue list and overall evaluation.
4. Download `论文审查问题清单.txt`.
5. Optionally download a DOCX with highlighted errors.

## Local files

- `data/uploads/`: uploaded original DOCX files.
- `data/results/`: review results and highlighted DOCX files.

## Evidence boundary

The repository contains the executable usage guide rather than review source code. The guide proves the documented workflow, local service and file locations, but not the accuracy of language, citation or figure review.
