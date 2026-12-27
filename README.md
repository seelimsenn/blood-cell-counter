# Blood cell counter

Counting red and white blood cells in microscope photos with classical computer vision, and
measuring how well it works. It starts from [a small OpenCV script](https://github.com/seelimsenn/OpenCV_Proje/blob/main/hucre-otsu.py)
I wrote and tuned by hand in May 2026, keeps that script as the baseline, and compares it with
candidate detection plus a trained scikit-learn classifier.
No deep learning.

![The web app: a round microscope view opens into the photo, and the OpenCV-only circles turn into the true cell edges](docs/demo.gif)

**This is a learning project, not a medical device.** Do not use it for diagnosis.

## Run it

Needs [uv](https://docs.astral.sh/uv/). Python 3.12 is installed by uv if it is missing.

```bash
uv sync
```

```bash
uv run cellcount serve
```

Then open http://127.0.0.1:8471. Six sample photos and the trained model are in the repository,
so the app works without downloading anything. The interface is in English and Turkish.

The page starts with one thing: with OpenCV only every cell is taken for a circle; OpenCV plus a
trained model finds its edge. Scroll and the round view opens into the photo; the switch morphs the outlines of one
method into those of the other. Both sets of outlines are the methods' real output, the frames
in between are only the transition.

Scrolling further tells the rest, one scene at a time:

1. what is on the photo (red cells, white cells);
2. three close-ups where a circle goes wrong;
3. OpenCV + model step by step on one photo: stain maps, edge votes, all candidates, the outline
   traced along 48 rays, and what the classifier keeps;
4. which groups of measurements the classifier leans on;
5. both methods on the six sample photos;
6. recall and precision in plain numbers;
7. real mistakes, and the red cell count error of every test photo;
8. your own photo; 9. the data and its gaps.

Every picture and number there comes from the code: `uv run cellcount explain` writes them to
`src/cellcount/web/static/story/` (about 140 KB, committed) after `download` and `train`.

To reproduce the numbers, fetch the dataset (about 8 MB) and run the steps:

```bash
uv run cellcount download
```

```bash
uv run cellcount split
```

```bash
uv run cellcount audit
```

```bash
uv run cellcount train
```

```bash
uv run cellcount evaluate --part val
```

```bash
uv run cellcount sweep
```

```bash
uv run cellcount evaluate --part test
```

```bash
uv run cellcount explain
```

```bash
uv run pytest
```

The test of the outline geometry needs [Node.js](https://nodejs.org/) and is skipped without it.

## Results

73 test photos, run after all settings were fixed. A found cell is correct if its box overlaps
a labelled box with IoU of at least 0.5. *Count MAE* is the average number of cells a photo's
count is off by. Intervals are 95 % bootstrap intervals. Source: `results/test.json`.

| Red cells | Precision | Recall | F1 | Count MAE |
|---|---:|---:|---:|---:|
| Original script | 0.433 | 0.173 | 0.248 (0.201 to 0.297) | 7.66 (6.49 to 9.05) |
| Original with the line 20 fix | 0.433 | 0.173 | 0.248 (0.201 to 0.297) | 7.66 (6.49 to 9.05) |
| OpenCV only (baseline, rescaled) | 0.574 | 0.459 | 0.510 (0.466 to 0.553) | 4.66 (3.56 to 5.95) |
| OpenCV + model (improved) | 0.706 | 0.808 | 0.753 (0.722 to 0.783) | 4.44 (3.65 to 5.28) |

| White cells | Precision | Recall | F1 | Count MAE |
|---|---:|---:|---:|---:|
| Original script | 0.059 | 0.051 | 0.055 (0.013 to 0.113) | 0.68 (0.54 to 0.83) |
| Original with the line 20 fix | 0.059 | 0.051 | 0.055 (0.013 to 0.113) | 0.68 (0.54 to 0.83) |
| OpenCV only (baseline, rescaled) | 0.923 | 0.462 | 0.615 (0.504 to 0.720) | 0.53 (0.41 to 0.67) |
| OpenCV + model (improved) | 1.000 | 0.987 | 0.994 (0.975 to 1.000) | 0.01 (0.00 to 0.05) |

How to read this:

* The improved method finds far more of the labelled cells and is wrong less often.
* **Its red cell count per photo is not measurably better.** The difference to the rescaled
  baseline is -0.22 cells (-1.24 to 0.75). The baseline misses cells and invents others, and the
  two errors partly cancel in a count. The improved method counts 1.8 cells too many per photo on
  average, some of which are real cells that nobody labelled.
* White cells are large and purple, so they are the easy part: 77 of 78 found, none wrong.
  That is a small number of cells.

On the 11 test photos whose labels cover most of the cells:

| Red cells, 11 photos | Precision | Recall | F1 | Count MAE |
|---|---:|---:|---:|---:|
| Baseline, rescaled | 0.697 | 0.443 | 0.541 (0.411 to 0.679) | 7.82 (3.00 to 12.77) |
| Improved | 0.897 | 0.677 | 0.771 (0.668 to 0.891) | 4.82 (1.20 to 8.46) |

Eleven photos are a hint, not a firm measurement. Note that recall is lower here than on all
photos: these are the images where crowded and faint cells were labelled too.

## How it works

**Baseline** (`baseline.py`). Hough circles, then thresholds on grey value and radius. The
constants are unchanged. Three variants:

* `original`: as written, including a slip on line 20 that passes `binary` instead of
  `binary_mask` to the closing step, which discards the opening before it.
* `fixed`: that line corrected. **It changes no count** on validation or test, because the mask
  only matters for a decision that the grey value already makes.
* `rescaled`: fixed, and the photo is shrunk so that cells have the size the constants were
  tuned for. This is the fair comparison. The tuned size (18.1 px) was measured on the original
  photo with the project's own size estimator, in the same unit as the BCCD size, not chosen by
  score.

**Improved** (`stain.py`, `candidates.py`, `features.py`, `train.py`, `improved.py`):

![The page walking through the method: stain map, edge votes, 178 candidates, one outline traced along 48 rays, 17 cells kept](docs/how.gif)

1. Turn colour into amount of stain relative to the background, so lighting matters less.
2. Every edge pixel votes for a cell centre. Around each centre, dynamic programming finds the
   best closed outline. Purple regions give the white cell candidates.
3. Describe each candidate with 56 numbers (stain profile, edge support, size, shape, votes).
4. A histogram gradient boosting classifier decides: background, red cell or white cell.
5. Keep the best candidates that do not overlap and score at least 0.8.

Unlabelled candidates are not automatically taught as background: many real cells have no label.

Which measurements matter was checked by shuffling one group of them at a time between the
validation candidates and watching the balanced accuracy fall (`results/importance.json`).
Groups overlap in what they measure, so read it as a hint, not a ranking. It changes nothing in
the method.

### How much the two chosen settings matter

`uv run cellcount sweep` (validation photos, `results/val_sweep.json`):

* Score limit 0.5 to 0.95: red cell F1 stays between 0.726 and 0.759. The limit 0.8 was taken for
  the best F1. A higher limit would lower the count error (3.44 at 0.9), mostly by skipping the
  cells that annotators skipped too.
* Baseline's tuned radius 15 to 22 px: red cell F1 0.510 to 0.599, white cell F1 0.440 to 0.712.
  The baseline depends strongly on this one number, and some values would score higher than 18.1.

## Data, split and labels

[BCCD](https://github.com/Shenggan/BCCD_Dataset) by Shenggan (MIT licence): 364 photos,
640×480. Red and white cells are counted, platelets are not.

**The split is by field, not by photo.** 31 groups (72 photos) show the same patch of blood with
the microscope stage moved slightly. Phase correlation finds them and each group stays in one
part: 218 train, 73 validation, 73 test (`splits/split.json`). The dataset's own lists put 20
such pairs on both sides of their test boundary.

**The labels are incomplete** (`results/label_audit.json`):

* 13 photos show cells but have no red cell label at all; 6 have no white cell label.
* 2 boxes are empty and 7 red cells are labelled twice. Both are dropped.
* In the median photo only about two thirds of the cell-coloured area is inside any box. Only 52
  photos reach 80 %.

Missing labels make correct detections count as mistakes, so precision and count error of a
method that finds more cells look worse than they are.

## Limitations

* One dataset, one microscope and staining routine. Nothing is known about other sources.
* The score limit was chosen on the validation photos, so validation numbers of the improved
  method are optimistic. Use the test numbers.
* Before the split existed, a few photos from all parts were looked at to understand the labels
  and to find duplicate fields. No method was run or tuned on test photos before the final run.
* Faint, elongated or cut-off cells and cells deep inside clumps are often missed; two heavily
  overlapping cells can become one.
* For uploaded photos the cell size is estimated and can be wrong; the app lets you correct it.
* Checked in Chrome. Safari, Firefox and screen readers were not fully tested.

![Both methods on one photo](docs/compare.png)

## How I made it

The starting point is my own script, [`hucre-otsu.py`](https://github.com/seelimsenn/OpenCV_Proje/blob/main/hucre-otsu.py); its constants are
still the baseline here. I chose the subject and the direction, tried the page myself and had it
redone until it was clear and detailed enough. I worked with an AI coding assistant (Claude) on
the code, the tests and the texts.

## Licence

Code: MIT (`LICENSE`). Photos and labels in `samples/`: BCCD, MIT (see `samples/README.md`).
The Archivo typeface is under the SIL Open Font License (see `src/cellcount/web/static/fonts/`).

## Türkçe özet

Mikroskop görüntülerinde alyuvar ve akyuvar sayan bir öğrenme projesi. Mayıs 2026'da yazıp elle
ayarladığım OpenCV betiği kıyas noktası olarak korunuyor; yanına klasik görüntü işlemeyle aday bulan ve
scikit-learn sınıflandırıcısıyla karar veren bir yöntem eklendi. Derin öğrenme yok. 73 test
görüntüsünde alyuvar F1'i ölçeği uyarlanmış yalnız OpenCV yönteminde 0,51, OpenCV + modelde 0,75; akyuvarda
0,62 ve 0,99. Fotoğraf başına alyuvar sayım hatasındaki fark (4,66 ve 4,44) istatistiksel
olarak belirsiz. Etiketler eksik ve veri tek bir kaynaktan. `uv sync` ve ardından
`uv run cellcount serve` ile Türkçe/İngilizce arayüz açılır. **Tıbbi tanı aracı değildir.**

Çıkış noktası kendi betiğim. Konuyu ve yönü ben seçtim, sayfayı kendim deneyip istediğim hale
gelene kadar değiştirttim. Kod, testler ve metinlerde yapay zekâ asistanıyla (Claude) çalıştım.
