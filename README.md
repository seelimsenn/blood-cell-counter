# Kan hücresi sayacı

**Türkçe** · [English](README.en.md)

Mikroskop fotoğraflarında alyuvarları ve akyuvarları klasik görüntü işlemeyle sayan ve bunu ne kadar
iyi yaptığını ölçen bir proje. Mayıs 2026'da yazıp elle ayarladığım
[küçük bir OpenCV betiğinden](https://github.com/seelimsenn/OpenCV_Proje/blob/main/hucre-otsu.py)
yola çıkıyor. O betik kıyas noktası olarak duruyor; karşısına önce aday hücreleri bulan, sonra eğitilmiş
bir scikit-learn sınıflandırıcısıyla karar veren bir yöntem konuyor. Derin öğrenme yok.

![Web sayfası: yuvarlak mikroskop görüntüsü fotoğrafa açılıyor, yalnız OpenCV'nin daireleri hücrelerin gerçek kenarlarına dönüşüyor](docs/demo-tr.gif)

**Bu bir öğrenme projesidir, tıbbi cihaz değildir.** Tanı için kullanmayın.

## Çalıştırma

[uv](https://docs.astral.sh/uv/) gerekiyor. Python 3.12 yoksa uv kendisi kurar.

```bash
uv sync
```

```bash
uv run cellcount serve
```

Sonra http://127.0.0.1:8471 adresini açın. Altı örnek fotoğraf ve eğitilmiş model depoda duruyor, yani
uygulama başka bir şey indirmeden çalışır. Arayüz Türkçe ve İngilizce.

Sayfa tek bir fikirle başlıyor: yalnız OpenCV her hücreyi daire sanıyor, OpenCV + eğitilmiş model
hücrenin kenarını buluyor. Aşağı kaydırınca yuvarlak görüntü fotoğrafa açılıyor; anahtar, bir yöntemin
çizgilerini ötekinin çizgilerine dönüştürüyor. İki uçtaki çizgiler yöntemlerin gerçek çıktısı, aradaki
kareler yalnızca geçiş.

Kaydırmaya devam edince gerisi sahne sahne anlatılıyor:

1. fotoğrafta ne var (alyuvarlar, akyuvarlar);
2. dairenin yetmediği üç yakın plan;
3. OpenCV + model bir fotoğraf üzerinde adım adım: boya haritaları, kenar oyları, bütün adaylar,
   48 ışın boyunca çizilen kenar ve sınıflandırıcının tuttukları;
4. sınıflandırıcının en çok hangi ölçü gruplarına dayandığı;
5. altı örnek fotoğrafta iki yöntem;
6. duyarlılık ve kesinlik, düz sayılarla;
7. gerçek hatalar ve her test fotoğrafının alyuvar sayım hatası;
8. kendi fotoğrafınız; 9. veri ve eksikleri.

Oradaki her görsel ve sayı koddan geliyor: `uv run cellcount explain` komutu, `download` ve `train`
adımlarından sonra bunları `src/cellcount/web/static/story/` klasörüne yazar (yaklaşık 140 KB, depoda).

Sayıları yeniden üretmek için veri setini indirin (yaklaşık 8 MB) ve adımları sırayla çalıştırın:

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

Kenar geometrisinin testi [Node.js](https://nodejs.org/) ister; yoksa atlanır.

## Sonuçlar

73 test fotoğrafı, bütün ayarlar kesinleştikten sonra ölçüldü. Bulunan bir hücre, kutusu etiketli bir
kutuyla en az 0,5 IoU ile örtüşüyorsa doğru sayılıyor (IoU: iki kutunun ortak alanı bölü birlikte
kapladıkları alan). *Sayım hatası (MAE)*, fotoğraf başına sayının ortalama kaç hücre şaştığı. Aralıklar
%95 bootstrap aralığı. Kaynak: `results/test.json`.

| Alyuvar | Kesinlik | Duyarlılık | F1 | Sayım hatası |
|---|---:|---:|---:|---:|
| İlk betik | 0,433 | 0,173 | 0,248 (0,201 - 0,297) | 7,66 (6,49 - 9,05) |
| İlk betik, 20. satır düzeltilmiş | 0,433 | 0,173 | 0,248 (0,201 - 0,297) | 7,66 (6,49 - 9,05) |
| Yalnız OpenCV (kıyas noktası, ölçeği uyarlanmış) | 0,574 | 0,459 | 0,510 (0,466 - 0,553) | 4,66 (3,56 - 5,95) |
| OpenCV + model (geliştirilmiş) | 0,706 | 0,808 | 0,753 (0,722 - 0,783) | 4,44 (3,65 - 5,28) |

| Akyuvar | Kesinlik | Duyarlılık | F1 | Sayım hatası |
|---|---:|---:|---:|---:|
| İlk betik | 0,059 | 0,051 | 0,055 (0,013 - 0,113) | 0,68 (0,54 - 0,83) |
| İlk betik, 20. satır düzeltilmiş | 0,059 | 0,051 | 0,055 (0,013 - 0,113) | 0,68 (0,54 - 0,83) |
| Yalnız OpenCV (kıyas noktası, ölçeği uyarlanmış) | 0,923 | 0,462 | 0,615 (0,504 - 0,720) | 0,53 (0,41 - 0,67) |
| OpenCV + model (geliştirilmiş) | 1,000 | 0,987 | 0,994 (0,975 - 1,000) | 0,01 (0,00 - 0,05) |

Nasıl okunmalı:

* Geliştirilmiş yöntem etiketli hücrelerin çok daha fazlasını buluyor ve daha az yanılıyor.
* **Fotoğraf başına alyuvar sayısı ölçülebilir biçimde daha iyi değil.** Ölçeği uyarlanmış kıyas
  noktasıyla fark -0,22 hücre (-1,24 ile 0,75 arası). Kıyas noktası bazı hücreleri kaçırıyor, bazılarını
  da uyduruyor; sayımda bu iki hata birbirini kısmen götürüyor. Geliştirilmiş yöntem fotoğraf başına
  ortalama 1,8 hücre fazla sayıyor; bunların bir kısmı kimsenin etiketlemediği gerçek hücreler.
* Akyuvarlar büyük ve mor, yani işin kolay kısmı: 78 hücrenin 77'si bulundu, yanlış yok. Bu, az sayıda
  hücre demek.

Etiketleri hücrelerin çoğunu kapsayan 11 test fotoğrafında:

| Alyuvar, 11 fotoğraf | Kesinlik | Duyarlılık | F1 | Sayım hatası |
|---|---:|---:|---:|---:|
| Kıyas noktası, ölçeği uyarlanmış | 0,697 | 0,443 | 0,541 (0,411 - 0,679) | 7,82 (3,00 - 12,77) |
| Geliştirilmiş | 0,897 | 0,677 | 0,771 (0,668 - 0,891) | 4,82 (1,20 - 8,46) |

On bir fotoğraf bir ipucudur, kesin bir ölçü değildir. Duyarlılığın burada bütün fotoğraflardakinden
düşük olduğuna dikkat edin: bunlar, sıkışık ve soluk hücrelerin de etiketlendiği görüntüler.

## Nasıl çalışıyor

**Kıyas noktası** (`baseline.py`). Hough daireleri, sonra gri değer ve yarıçap üzerinde eşikler. Sabitler
değişmedi. Üç sürümü var:

* `original`: yazıldığı gibi. 20. satırdaki dalgınlık da duruyor: kapama adımına `binary_mask` yerine
  `binary` veriliyor, bu da bir önceki açma adımının sonucunu çöpe atıyor.
* `fixed`: o satır düzeltilmiş. Doğrulama ve test fotoğraflarında **hiçbir sayımı değiştirmiyor**, çünkü
  maske yalnızca gri değerin zaten verdiği bir kararda kullanılıyor.
* `rescaled`: düzeltilmiş, ayrıca fotoğraf, hücreler sabitlerin ayarlandığı boya gelecek kadar
  küçültülmüş. Adil karşılaştırma bu. Ayarın yapıldığı boy (18,1 piksel), ilk fotoğraf üzerinde projenin
  kendi boyut tahmincisiyle ve BCCD boyuyla aynı birimde ölçüldü; puana bakılarak seçilmedi.

**Geliştirilmiş yöntem** (`stain.py`, `candidates.py`, `features.py`, `train.py`, `improved.py`):

![Sayfa yöntemi adım adım gösteriyor: boya haritası, kenar oyları, 178 aday, 48 ışın boyunca çizilen bir kenar, tutulan 17 hücre](docs/how-tr.gif)

1. Renk, arka plana göre boya miktarına çevriliyor; böylece ışığın etkisi azalıyor.
2. Her kenar pikseli bir hücre merkezine oy veriyor. Her merkezin çevresinde dinamik programlama en iyi
   kapalı kenarı buluyor. Akyuvar adayları mor bölgelerden geliyor.
3. Her aday 56 sayıyla anlatılıyor (boya profili, kenar desteği, boyut, şekil, oylar).
4. Histogram tabanlı gradyan artırma sınıflandırıcısı (çok sayıda küçük karar ağacı) karar veriyor:
   arka plan, alyuvar ya da akyuvar.
5. Birbiriyle çakışmayan ve puanı en az 0,8 olan en iyi adaylar tutuluyor.

Etiketsiz adaylar modele hemen arka plan diye öğretilmiyor: birçok gerçek hücrenin etiketi yok.

Hangi ölçülerin önemli olduğuna, doğrulama adayları arasında her seferinde bir ölçü grubu karıştırılıp
dengeli doğruluğun ne kadar düştüğüne bakılarak karar verildi (`results/importance.json`). Grupların
ölçtükleri birbiriyle örtüşüyor; bu yüzden bir sıralama değil, ipucu olarak okuyun. Yöntemde hiçbir şeyi
değiştirmiyor.

### Seçilen iki ayar ne kadar önemli

`uv run cellcount sweep` (doğrulama fotoğrafları, `results/val_sweep.json`):

* Puan sınırı 0,5 ile 0,95 arasında: alyuvar F1'i 0,726 ile 0,759 arasında kalıyor. 0,8 sınırı en iyi F1
  için alındı. Daha yüksek bir sınır sayım hatasını düşürürdü (0,9'da 3,44), ama bunu çoğunlukla,
  etiketleyenlerin de atladığı hücreleri atlayarak yapardı.
* Kıyas noktasının ayar yarıçapı 15 ile 22 piksel arasında: alyuvar F1'i 0,510 ile 0,599, akyuvar F1'i
  0,440 ile 0,712 arasında. Kıyas noktası bu tek sayıya çok bağlı ve bazı değerler 18,1'den daha yüksek
  puan verirdi.

## Veri, bölme ve etiketler

[BCCD](https://github.com/Shenggan/BCCD_Dataset), Shenggan'ın veri seti (MIT lisansı): 364 fotoğraf,
640×480. Alyuvar ve akyuvarlar sayılıyor, trombositler sayılmıyor.

**Bölme fotoğrafa göre değil, bölgeye göre.** 31 grup (72 fotoğraf), mikroskop tablası biraz kaydırılarak
çekilmiş aynı kan bölgesini gösteriyor. Faz korelasyonu bunları buluyor ve her grup tek parçada kalıyor:
218 eğitim, 73 doğrulama, 73 test (`splits/split.json`). Veri setinin kendi listeleri, böyle 20 çifti test
sınırının iki yanına dağıtıyor.

**Etiketler eksik** (`results/label_audit.json`):

* 13 fotoğrafta hücre var ama hiç alyuvar etiketi yok; 6'sında akyuvar etiketi yok.
* 2 kutu boş, 7 alyuvar iki kez etiketlenmiş. İkisi de atılıyor.
* Ortanca fotoğrafta hücre rengindeki alanın ancak üçte ikisi kadarı bir kutunun içinde. %80'e yalnız 52
  fotoğraf ulaşıyor.

Etiketi olmayan hücreyi doğru bulmak hata sayılıyor. Bu yüzden daha çok hücre bulan bir yöntemin kesinliği
ve sayım hatası, olduğundan kötü görünüyor.

## Sınırlar

* Tek veri seti, tek mikroskop ve boyama düzeni. Başka kaynaklar için bir şey söylenemez.
* Puan sınırı doğrulama fotoğraflarında seçildi, yani geliştirilmiş yöntemin doğrulama sayıları iyimser.
  Test sayılarını kullanın.
* Bölme yapılmadan önce, etiketleri anlamak ve eş bölgeleri bulmak için her parçadan birkaç fotoğrafa
  bakıldı. Son ölçümden önce test fotoğraflarında hiçbir yöntem çalıştırılmadı ya da ayarlanmadı.
* Soluk, uzun ya da kenarda kesilmiş hücreler ve kümelerin içindeki hücreler sık sık kaçıyor; çok binişen
  iki hücre tek hücre olabiliyor.
* Yüklenen fotoğraflarda hücre boyu tahmin ediliyor ve yanlış çıkabilir; uygulamada düzeltilebiliyor.
* Chrome'da denendi. Safari, Firefox ve ekran okuyucular tam olarak sınanmadı.

![Bir fotoğrafta iki yöntem](docs/compare-tr.png)

## Nasıl yaptım

Çıkış noktası kendi betiğim, [`hucre-otsu.py`](https://github.com/seelimsenn/OpenCV_Proje/blob/main/hucre-otsu.py);
sabitleri burada hâlâ kıyas noktası. Konuyu ve yönü ben seçtim, sayfayı kendim denedim ve yeterince açık
ve ayrıntılı olana kadar değiştirttim. Kod, testler ve metinlerde yapay zekâ asistanıyla (Claude) çalıştım.

## Lisans

Kod: MIT (`LICENSE`). `samples/` içindeki fotoğraflar ve etiketler: BCCD, MIT (bkz. `samples/README.md`).
Archivo yazı tipi SIL Open Font License altında (bkz. `src/cellcount/web/static/fonts/`).
