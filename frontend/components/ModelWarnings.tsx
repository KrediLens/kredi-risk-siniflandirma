/** Sahte model ya da geçici eşik kullanıldığında sonucun gerçek olmadığını söyleyen uyarı. */
export default function ModelWarnings({ isMock, provisional }: { isMock: boolean; provisional: boolean }) {
  if (!isMock && !provisional) return null;
  return (
    <div role="alert" className="rounded-md border border-risk-mid/50 bg-amber-50 px-4 py-3 text-sm text-risk-mid">
      <p className="font-semibold">
        <span aria-hidden="true">! </span>Bu sonuç gerçek değildir
      </p>
      <ul className="mt-1 list-disc pl-5">
        {isMock && <li>Sahte (mock) model kullanıldı: eğitilmiş model dosyası yüklü değil.</li>}
        {provisional && <li>Risk grubu geçici eşiklerle belirlendi; kalibre eşikler henüz tanımlı değil.</li>}
      </ul>
    </div>
  );
}
