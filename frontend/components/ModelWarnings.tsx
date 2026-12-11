/**
 * Sahte model ya da geçici eşik kullanıldığında sonucun gerçek olmadığını söyleyen uyarı.
 * provisional null ise eşiklerin geçici olup olmadığı bilinmiyordur (kayıtla saklanmaz); bu ayrıca belirtilir.
 */
export default function ModelWarnings({ isMock, provisional }: { isMock: boolean; provisional: boolean | null }) {
  const unknownNote = "Bu kaydın risk grubu eşiklerinin geçici mi kalibre mi olduğu kaydedilmemiş.";
  if (!isMock && provisional === false) return null;
  if (!isMock && provisional === null) {
    return (
      <p role="note" className="rounded-lg border border-line bg-surface px-4 py-3 text-sm text-muted">
        {unknownNote} Kayıt, şu an yüklü olandan farklı bir model ya da eşikle üretilmiş.
      </p>
    );
  }
  return (
    <div role="alert" className="rounded-lg border border-risk-mid/50 bg-risk-mid-bg px-4 py-3 text-sm text-risk-mid">
      <p className="font-semibold">
        <span aria-hidden="true">! </span>Bu sonuç gerçek değildir
      </p>
      <ul className="mt-1 list-disc pl-5">
        {isMock && <li>Sahte (mock) model kullanıldı: eğitilmiş model dosyası yüklü değil.</li>}
        {provisional === true && <li>Risk grubu geçici eşiklerle belirlendi; kalibre eşikler henüz tanımlı değil.</li>}
        {provisional === null && <li>{unknownNote}</li>}
      </ul>
    </div>
  );
}
