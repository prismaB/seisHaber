import { date, text, label, type RecordItem } from "./api";

type Props = {
  resource: string;
  item: RecordItem | null;
  readOnly: boolean;
  save: (body: unknown) => void;
};

export function Editor({ resource, item, save, readOnly }: Props) {
  if (resource === "users") {
    if (item)
      return (
        <>
          <h2>{text(item.name)}</h2>
          <p>
            {text(item.username) || text(item.email)} ·{" "}
            {text(item.clubPosition)}
          </p>
          <p>
            {label(item.role)} · {item.active ? "Etkin" : "Devre dışı"}
          </p>
          {!!item.active && !readOnly && (
            <button
              onClick={() => {
                if (
                  confirm(
                    "Hesap devre dışı bırakılsın ve tüm oturumları kapatılsın mı?",
                  )
                )
                  save({ active: false });
              }}
            >
              Devre dışı bırak
            </button>
          )}
        </>
      );
    return (
      <form
        onSubmit={(e) => {
          e.preventDefault();
          save(Object.fromEntries(new FormData(e.currentTarget)));
        }}
      >
        <h2>Kullanıcı ekle</h2>
        <label>
          Görünen ad
          <input name="name" maxLength={120} required />
        </label>
        <label>
          Kullanıcı adı
          <input name="username" maxLength={64} autoComplete="off" required />
        </label>
        <label>
          İlk parola
          <input
            name="password"
            type="password"
            autoComplete="new-password"
            minLength={12}
            maxLength={128}
            required
          />
        </label>
        <label>
          Kulüp pozisyonu
          <input name="clubPosition" maxLength={120} required />
        </label>
        <label>
          Yetki
          <select name="role" defaultValue="VIEWER">
            <option value="VIEWER">Görüntüleyici</option>
            <option value="EDITOR">Editör</option>
            <option value="ADMIN">Yönetici</option>
          </select>
        </label>
        <button className="primary">Kaydet</button>
      </form>
    );
  }
  if (!item) return null;
  const url = text((item.news as RecordItem)?.url);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save(Object.fromEntries(new FormData(e.currentTarget)));
      }}
    >
      <h2>Özet ayrıntısı</h2>
      <label>
        Başlık
        <input
          name="editedTitle"
          defaultValue={text(item.editedTitle || item.title)}
          readOnly={readOnly}
          required
        />
      </label>
      <label>
        Özet
        <textarea
          name="editedBody"
          defaultValue={text(item.editedBody || item.body)}
          readOnly={readOnly}
          required
        />
      </label>
      <p>
        {text(item.provider)} · {text(item.version)} · {date(item.createdAt)}
      </p>
      {/^https:\/\/(arstechnica\.com|x\.com)\//.test(url) && (
        <a href={url} target="_blank" rel="noreferrer">
          Orijinal içeriği aç
        </a>
      )}
      {!readOnly && <button className="primary">Kaydet</button>}
      <button
        type="button"
        onClick={(e) => {
          const data = new FormData(e.currentTarget.form!);
          void navigator.clipboard.writeText(
            data.get("editedTitle") + "\n\n" + data.get("editedBody"),
          );
        }}
      >
        Metni kopyala
      </button>
    </form>
  );
}
