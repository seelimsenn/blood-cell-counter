# Örnek görüntüler

**Türkçe** · [English](README.en.md)

Altı kan yayması fotoğrafı ve etiketleri, hiç değiştirilmeden
[BCCD veri setinden](https://github.com/Shenggan/BCCD_Dataset) alındı, commit
`d272fb14cdff6e473fafeeeba32aba5f560e9e43`.

Bu projedeki bölmenin **test** parçasına aitler, bu yüzden bunlara bakarak hiçbir ayar yapmayın.

## Nasıl seçildiler

Gözle değil, bir kuralla (`src/cellcount/samples.py`):

1. iyi etiketlenmiş test görüntüleri alınıyor (bkz. `results/label_audit.json`),
2. her bölgeden en çok bir görüntü tutuluyor (ada göre ilki),
3. etiketli alyuvar sayısına göre sıralanıyor,
4. en azdan en çoğa, eşit aralıklarla altı tanesi alınıyor.

Yeniden çalıştırmak için: `uv run python -m cellcount.samples`.

## Görüntülerin ve etiketlerin lisansı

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
