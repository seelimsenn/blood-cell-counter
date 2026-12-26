// Every sentence the page can say, in both languages.

import { WORDS } from "./words.js";

const TEXT = {
  tr: {
    title: "Kan hücresi sayacı",
    improved: "OpenCV + model",
    baseline: "Yalnız OpenCV",
    newShort: "OpenCV + model",
    oldShort: "Yalnız OpenCV",
    methodChoice: "Sayma yöntemi",
    samples: "Örnek fotoğraflar",
    sample: (n) => `Örnek ${n}`,
    language: "Dil",
    upload: "Görüntü yükle",
    photo: "Kan yayması fotoğrafı",

    red: (n) => `${n} alyuvar`,
    white: (n) => `${n} akyuvar`,
    noWhite: "akyuvar yok",
    searching: "Hücreler aranıyor",
    failed: "Sayım yapılamadı",
    nothingHelp: "Fotoğraf bulanık olabilir ya da büyütmesi çok farklıdır. Alyuvar boyunu değiştirmeyi ya da başka bir fotoğrafı deneyin.",

    size: "Alyuvar boyu",
    sizeValue: (n) => `${n} piksel`,

    not_an_image: "Bu dosya fotoğraf olarak açılamadı. JPG, PNG ya da WebP biçiminde bir dosya seçin.",
    too_large: "Dosya 10 MB sınırını aşıyor. Daha küçük bir kopyasını seçin.",
    too_many_pixels: "Fotoğraf 40 megapikselden büyük. Küçültüp yeniden yükleyin.",
    offline: "Sunucuya ulaşılamıyor. Terminalde “uv run cellcount serve” komutunu çalıştırın, sonra yeniden deneyin.",
    unexpected: "Bu fotoğraf işlenirken bir hata oluştu. Yeniden deneyin ya da başka bir fotoğraf seçin.",
    retry: "Yeniden dene",

    resultsMissing: "Sonuçlar henüz ölçülmedi",
    resultsHow: "Şu komut iki yöntemi de test fotoğraflarında ölçer ve tabloyu buraya getirir:",
    redPlural: "Alyuvar",
    whitePlural: "Akyuvar",
    recall: "Etiketli hücrelerin bulunan payı",
    precision: "Bulunanların etiketle eşleşen payı",
    f1: "F1, bu iki payın dengesi",
    countError: "Fotoğraf başına sayım hatası",
    resultsMeaning: "Paylar 1’e, sayım hatası 0’a ne kadar yakınsa o kadar iyi. F1’in altındaki aralık, başka fotoğraflar seçilseydi değerin ne kadar oynayabileceğini gösterir (%95 güven aralığı).",
    resultsUnclear: "Alyuvar sayım hatasındaki fark küçük ve belirsiz: güven aralığı sıfırı içeriyor. OpenCV + model daha çok hücre buluyor, ama fotoğraf başına sayıda daha isabetli olduğu söylenemez.",
    resultsCertain: (cells) =>
      `1,00–1,00 aralığı kesinlik demek değildir. Örnek küçüktür (etiketlerde ${cells}) ve neredeyse hiç hata içermez; aynı fotoğraflardan yeniden örnek çekmek, içlerinde olmayan bir hatayı gösteremez. Başka fotoğraflarda hata çıkabilir.`,
    resultsLabels: (n, old, fresh) =>
      `Veri kümesinde etiketsiz bırakılmış alyuvarlar var, bunları bulmak hata sayılıyor. Bu fotoğrafların yalnız ${n} tanesinde etiketler hücrelerin çoğunu kapsıyor. Onlarda alyuvar F1 değeri yalnız OpenCV ile ${old}, OpenCV + model ile ${fresh}. Bu kadar az fotoğraf bir ipucu verir, kesin bir ölçü vermez.`,

    notMedical: "Tıbbi tanı aracı değildir.",
    source: "Fotoğraflar ve etiketler MIT lisanslı",
    sourceLink: "BCCD veri kümesinden",

    intro: "Bu fotoğraftaki kan hücrelerini sayıyoruz.",
    newSays: "OpenCV çiziyor, öğrenen model karar veriyor.",
    oldSays: "Yalnız OpenCV: her hücreyi daire sanıyor.",
    redWord: () => "alyuvar",
    whiteWord: () => "akyuvar",
    down: "Yalnız OpenCV ile kıyaslayın",
    sizeHelp: "Boy fotoğraftan tahmin edildi. Daire bir alyuvar kadar değilse düzeltin.",
    resultsTitle: "Etiketli her 100 hücreden kaçını buluyor?",
    resultsSub: (n) => `İki yöntemin de görmediği ${n} fotoğrafta ölçüldü.`,
    honest: "OpenCV + modelin bulduklarının bir kısmı etiketlerde yok.",
    honestUnclear: "OpenCV + modelin bulduklarının bir kısmı etiketlerde yok ve fotoğraf başına alyuvar sayısı belirgin biçimde iyileşmedi.",
    details: "Ayrıntılar",
  },

  en: {
    title: "Blood cell counter",
    improved: "OpenCV + model",
    baseline: "OpenCV only",
    newShort: "OpenCV + model",
    oldShort: "OpenCV only",
    methodChoice: "Counting method",
    samples: "Sample photos",
    sample: (n) => `Sample ${n}`,
    language: "Language",
    upload: "Upload a photo",
    photo: "Photo of a blood smear",

    red: (n) => `${n} red ${n === 1 ? "cell" : "cells"}`,
    white: (n) => `${n} white ${n === 1 ? "cell" : "cells"}`,
    noWhite: "no white cells",
    searching: "Looking for cells",
    failed: "The count did not run",
    nothingHelp: "The photo may be blurred, or its magnification very different. Try changing the red cell size, or another photo.",

    size: "Red cell size",
    sizeValue: (n) => `${n} pixels`,

    not_an_image: "This file could not be opened as a photo. Choose a JPG, PNG or WebP file.",
    too_large: "The file is over the 10 MB limit. Choose a smaller copy.",
    too_many_pixels: "The photo is over 40 megapixels. Make it smaller and upload it again.",
    offline: "The server cannot be reached. Run “uv run cellcount serve” in a terminal, then try again.",
    unexpected: "Something went wrong with this photo. Try again, or choose another one.",
    retry: "Try again",

    resultsMissing: "The results have not been measured yet",
    resultsHow: "This command measures both methods on the test photos and brings the table here:",
    redPlural: "Red cells",
    whitePlural: "White cells",
    recall: "Share of labelled cells that were found",
    precision: "Share of found cells that match a label",
    f1: "F1, the balance of the two",
    countError: "Counting error per photo",
    resultsMeaning: "The closer the shares are to 1 and the counting error to 0, the better. The range under F1 shows how far it could move had other photos been drawn (95% confidence interval).",
    resultsUnclear: "The difference in the red cell counting error is small and uncertain: its confidence interval includes zero. OpenCV + model finds more cells, but it cannot be said to get the count per photo closer.",
    resultsCertain: (cells) =>
      `A range of 1.00–1.00 is not certainty. The sample is small (${cells} in the labels) with next to no mistakes in it, and redrawing from the same photos cannot show a mistake they do not contain. Other photos could.`,
    resultsLabels: (n, old, fresh) =>
      `The dataset leaves some red cells unlabelled, and finding those counts as a mistake. Only ${n} of these photos have labels that cover most of the cells. On them, F1 for red cells is ${old} with OpenCV only and ${fresh} with OpenCV + model. So few photos give a hint, not a firm measure.`,

    notMedical: "Not a medical device.",
    source: "Photos and labels come from the MIT-licensed",
    sourceLink: "BCCD dataset",

    intro: "We count the blood cells in this photo.",
    newSays: "OpenCV draws, a trained model decides.",
    oldSays: "OpenCV only: every cell is taken for a circle.",
    redWord: (n) => (n === 1 ? "red cell" : "red cells"),
    whiteWord: (n) => (n === 1 ? "white cell" : "white cells"),
    down: "Compare with OpenCV only",
    sizeHelp: "The size was estimated from the photo. If the circle is not as large as a red cell, adjust it.",
    resultsTitle: "How many of every 100 labelled cells does it find?",
    resultsSub: (n) => `Measured on ${n} photos neither method had seen.`,
    honest: "Some of what OpenCV + model finds is not in the labels.",
    honestUnclear: "Some of what OpenCV + model finds is not in the labels, and the number of red cells per photo did not measurably improve.",
    details: "Details",
  },
};

Object.assign(TEXT.tr, WORDS.tr);
Object.assign(TEXT.en, WORDS.en);

const STORAGE_KEY = "language";

export let language = localStorage.getItem(STORAGE_KEY);
if (!(language in TEXT)) language = navigator.language.startsWith("tr") ? "tr" : "en";

export function chooseLanguage(name) {
  language = name;
  localStorage.setItem(STORAGE_KEY, name);
}

/** The text for a key. Some texts are functions of numbers or of other texts. */
export function say(key, ...values) {
  const text = TEXT[language][key];
  return typeof text === "function" ? text(...values) : text;
}

/** 0.87 is written 0,87 in Turkish. */
export function decimal(value, digits) {
  return value.toLocaleString(language, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function percent(value) {
  return value.toLocaleString(language, { style: "percent" });
}
