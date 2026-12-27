# Sample images

[Türkçe](README.md) · **English**

Six blood smear images and their labels, unchanged, from the
[BCCD dataset](https://github.com/Shenggan/BCCD_Dataset), commit
`d272fb14cdff6e473fafeeeba32aba5f560e9e43`.

They belong to the **test** part of this project's split, so do not tune anything on them.

## How they were chosen

By a rule, not by eye (`src/cellcount/samples.py`):

1. take the test images that are well labelled (see `results/label_audit.json`),
2. keep at most one image of each field (the first by name),
3. sort by the number of labelled red cells,
4. take six that are evenly spaced, from the fewest to the most.

Run it again with `uv run python -m cellcount.samples`.

## Licence of the images and labels

```
MIT License

Copyright (c) 2017 shenggan

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
