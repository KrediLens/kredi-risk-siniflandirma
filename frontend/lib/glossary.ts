/** Arayüzde geçen terimlerin kısa açıklamaları. Sayı içermez; tanımlar genel geçerdir. */
export interface Term {
  term: string;
  description: string;
}

export const FORM_TERMS: Term[] = [
  {
    term: "Borç/gelir oranı",
    description:
      "Aylık borç ödemelerinin (bu kredi ve konut kredisi dışında) beyan edilen aylık gelire oranı. Aylık geliri 5.000 $, borç ödemesi 1.000 $ olan biri için %20.",
  },
  {
    term: "FICO puanı",
    description:
      "ABD'de kullanılan, 300 ile 850 arasındaki kredi puanı. Yüksek puan, geçmiş borçların daha düzenli ödendiğini gösterir.",
  },
  {
    term: "Kart limiti kullanım oranı",
    description: "Kredi kartı ve benzeri döner kredilerde kullanılan tutarın toplam limite oranı.",
  },
  {
    term: "Kredi sorgusu",
    description: "Başvuranın yeni bir kredi için başvurduğunda kredi kuruluşunun kredi raporunu sorgulaması.",
  },
  {
    term: "Gecikme",
    description: "Bir ödemenin vadesinden en az 30 gün sonra yapılmış olması.",
  },
];

export const RESULT_TERMS: Term[] = [
  {
    term: "Geri ödenmeme olasılığı",
    description:
      "Modelin, benzer bilgilere sahip başvuruların ne kadarının krediyi geri ödemediğine dayanarak verdiği tahmin. Kesinlik bildirmez.",
  },
  {
    term: "Risk grubu",
    description:
      "Olasılığın iki eşik değerle karşılaştırılmasıyla belirlenen grup: Düşük, Orta ya da Yüksek. Onay ya da red kararı değildir.",
  },
  {
    term: "Eşik",
    description: "Grupları birbirinden ayıran olasılık sınırı. Eşikler değişirse aynı olasılık başka bir gruba düşebilir.",
  },
  {
    term: "Gerekçe",
    description:
      "Modelin bu başvuru için hesabında hangi bilginin sonucu hangi yöne çektiğinin dökümü. Nedensellik göstermez.",
  },
  ...FORM_TERMS.slice(0, 3),
];

export const MODEL_TERMS: Term[] = [
  {
    term: "ROC-AUC",
    description:
      "Modelin, krediyi ödemeyen bir başvuruya ödeyen bir başvurudan daha yüksek olasılık verme sıklığı. 0,5 rastgele tahmine, 1 kusursuz sıralamaya karşılık gelir.",
  },
  {
    term: "%95 güven aralığı",
    description:
      "Ölçütün, doğrulama kümesi yeniden örneklenerek hesaplanan belirsizlik aralığı. İki modelin aralıkları örtüşüyorsa aradaki fark kesin sayılmaz.",
  },
  {
    term: "KS",
    description:
      "Kolmogorov–Smirnov istatistiği: ödeyen ve ödemeyen başvuruların olasılık dağılımları arasındaki en büyük fark. Yüksek değer daha iyi ayrımı gösterir.",
  },
  {
    term: "Brier",
    description: "Tahmin edilen olasılık ile gerçekleşen sonuç arasındaki farkın karelerinin ortalaması. Düşük değer daha iyidir.",
  },
  {
    term: "ECE",
    description:
      "Beklenen kalibrasyon hatası: tahmin edilen olasılıkların gerçekleşen oranlardan ortalama sapması. Düşük değer, olasılıkların daha güvenilir olduğunu gösterir.",
  },
];
