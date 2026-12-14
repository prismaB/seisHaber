import { useState } from "react";
import { NavLink, useLocation, Navigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Menu,
  Newspaper,
  Bookmark,
  Archive,
  FileText,
  Users,
  RefreshCw,
} from "lucide-react";
import { api, date, text, label, type User, type RecordItem } from "./api";
import { Modal } from "./Modal";
import { Editor } from "./Editor";
const links = [
  ["/", "Haberler", Newspaper],
  ["/summaries", "Özetlenen Haberler", FileText],
  ["/saved", "Kaydedilenler", Bookmark],
  ["/archive", "Arşiv", Archive],
  ["/users", "Kullanıcılar", Users],
] as const;
export function App() {
  const client = useQueryClient();
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<{ user: User }>("auth/me"),
  });
  const [open, setOpen] = useState(false);
  const [profile, setProfile] = useState(false);
  const location = useLocation();
  const [error, setError] = useState("");
  const [passwordOpen, setPasswordOpen] = useState(false);
  if (me.isPending)
    return (
      <main className="center" aria-live="polite">
        Oturum kontrol ediliyor…
      </main>
    );
  if (!me.data)
    return (
      <Login onLogin={() => client.invalidateQueries({ queryKey: ["me"] })} />
    );
  const user = me.data.user;
  const path = location.pathname;
  if (user.mustChangePassword) return <FirstLogin />;
  if (
    !links.some(([url]) => url === path) ||
    (path === "/users" && user.role !== "ADMIN")
  )
    return <Navigate to="/" replace />;
  return (
    <div className="shell">
      <aside className={open ? "open" : ""}>
        <div className="brand">
          <Brand /> <small>SEIS çalışma alanı</small>
        </div>
        <nav aria-label="Ana gezinme">
          {links
            .filter((_, i) => i < 4 || user.role === "ADMIN")
            .map(([href, label, Icon], i) => (
              <div key={href}>
                {i === 4 && <p className="nav-caption">Yönetim</p>}
                <NavLink to={href} end onClick={() => setOpen(false)}>
                  <Icon size={16} />
                  {label}
                </NavLink>
              </div>
            ))}
        </nav>
        <div className="sidebar-foot">Özel editoryal alan</div>
      </aside>
      <div className="workspace">
        <header>
          <button
            className="menu"
            aria-label="Menüyü aç"
            onClick={() => setOpen(!open)}
          >
            <Menu size={18} />
          </button>
          <span>{links.find((l) => l[0] === path)?.[1] ?? "Haberler"}</span>
          <div className="profile">
            <button
              onClick={() => setProfile(!profile)}
              aria-expanded={profile}
            >
              <span className="avatar">{user.name.slice(0, 1)}</span>
              <span>
                {user.name}
                <small>{user.clubPosition}</small>
              </span>
            </button>
            {profile && (
              <div className="dropdown">
                <p>{user.username || user.email}</p>
                <button
                  onClick={() => {
                    setPasswordOpen(true);
                    setProfile(false);
                  }}
                >
                  Parolayı değiştir
                </button>
                <button
                  onClick={async () => {
                    await api("auth/logout", "POST");
                    client.clear();
                    void me.refetch();
                  }}
                >
                  Çıkış yap
                </button>
              </div>
            )}
          </div>
        </header>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {passwordOpen && (
          <Modal title="Parola değiştir" onClose={() => setPasswordOpen(false)}>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  await api(
                    "auth/change-password",
                    "POST",
                    Object.fromEntries(new FormData(e.currentTarget)),
                  );
                  window.location.reload();
                } catch (e) {
                  setError((e as Error).message);
                }
              }}
            >
              <h2>Parola değiştir</h2>
              <label>
                Mevcut parola
                <input
                  type="password"
                  name="currentPassword"
                  autoComplete="current-password"
                  required
                />
              </label>
              <label>
                Yeni parola
                <input
                  type="password"
                  name="newPassword"
                  autoComplete="new-password"
                  minLength={12}
                  required
                />
              </label>
              <button className="primary">Parolayı kaydet</button>
            </form>
          </Modal>
        )}
        <Workspace key={path} path={path} user={user} />
      </div>
    </div>
  );
}
function Login({ onLogin }: { onLogin: () => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <main className="login">
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError("");
          try {
            const data = new FormData(e.currentTarget);
            await api("auth/login", "POST", Object.fromEntries(data));
            onLogin();
          } catch (e) {
            setError((e as Error).message);
          } finally {
            setBusy(false);
          }
        }}
      >
        <h1>Çalışma alanına giriş</h1>
        <p>SEIS editoryal ekibi</p>
        <label>
          Kullanıcı adı veya e-posta
          <input name="username" type="text" autoComplete="username" required />
        </label>
        <label>
          Parola
          <input
            name="password"
            type="password"
            autoComplete="current-password"
            required
          />
        </label>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <button className="primary" disabled={busy}>
          {busy ? "Giriş yapılıyor…" : "Giriş yap"}
        </button>
      </form>
    </main>
  );
}
function Workspace({ path, user }: { path: string; user: User }) {
  const client = useQueryClient();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<RecordItem | null>(null);
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);
  const resource =
    path === "/saved" || path === "/archive" || path === "/"
      ? "news"
      : path.slice(1);
  const params = new URLSearchParams({
    page: String(page),
    search,
    ...(path === "/saved" ? { saved: "true" } : {}),
    ...(path === "/archive" ? { status: "ARCHIVED" } : {}),
  });
  const query = useQuery({
    queryKey: [resource, path, search, page],
    queryFn: () =>
      api<{ items: RecordItem[]; total: number } & Record<string, unknown>>(
        resource + "?" + params,
      ),
  });
  const mutate = async (url: string, method: string, body?: unknown) => {
    try {
      setError("");
      await api(url, method, body);
      await client.invalidateQueries({ queryKey: [resource] });
      setSelected(null);
      setCreating(false);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const items = (query.data?.items ?? []).filter(
    (i) =>
      resource === "news" ||
      Object.values([
        i.name,
        i.username,
        i.email,
        i.title,
        i.editedTitle,
        i.body,
      ]).some((v) =>
        text(v)
          .toLocaleLowerCase("tr")
          .includes(search.toLocaleLowerCase("tr")),
      ),
  );
  return (
    <main className="content">
      <div className="toolbar">
        <input
          aria-label="Ara"
          placeholder="Ara…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
        <button onClick={() => query.refetch()} aria-label="Yenile">
          <RefreshCw size={15} />
        </button>
        {resource === "users" && (
          <button className="primary" onClick={() => setCreating(true)}>
            Ekle
          </button>
        )}
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {query.isPending ? (
        <p className="empty">Yükleniyor…</p>
      ) : query.isError ? (
        <p className="error" role="alert">
          {query.error.message}
        </p>
      ) : (
        <>
          <div className="list">
            {items.length === 0 ? (
              <div className="empty">
                <h2>Henüz kayıt yok</h2>
                <p>Bu görünümde gösterilecek kayıt bulunamadı.</p>
              </div>
            ) : (
              items.map((item) => (
                <button
                  className="row"
                  key={item.id}
                  onClick={() => setSelected(item)}
                >
                  <span className="row-main">
                    <span className="row-title">
                      {text(item.editedTitle) ||
                        text(item.title) ||
                        text(item.content) ||
                        text(item.name) ||
                        text(item.displayName) ||
                        text(item.action)}
                    </span>
                    <small>
                      {text(item.username) ||
                        text(item.email) ||
                        text(
                          (item.source as Record<string, unknown>)?.displayName,
                        )}
                      {resource === "users" && (
                        <>
                          {" "}
                          · {text(item.clubPosition)} ·{" "}
                          {item.active ? "Etkin" : "Devre dışı"}
                        </>
                      )}
                    </small>
                  </span>
                  <span className="muted">
                    {label(item.status) ||
                      label(item.role) ||
                      (item.enabled === undefined
                        ? ""
                        : item.enabled
                          ? "Etkin"
                          : "Devre dışı")}
                  </span>
                  <time>{date(item.publishedAt || item.createdAt)}</time>
                </button>
              ))
            )}
          </div>
          {resource === "news" && (
            <footer>
              <span>{query.data?.total ?? 0} kayıt</span>
              <button disabled={page === 1} onClick={() => setPage(page - 1)}>
                Önceki
              </button>
              <span>{page}</span>
              <button
                disabled={page * 25 >= Number(query.data?.total ?? 0)}
                onClick={() => setPage(page + 1)}
              >
                Sonraki
              </button>
            </footer>
          )}
        </>
      )}
      {(selected || creating) && (
        <Modal
          title="Kayıt ayrıntısı"
          onClose={() => {
            setSelected(null);
            setCreating(false);
          }}
        >
          {error && <p role="alert">{error}</p>}
          {resource === "news" ? (
            <>
              <h2>{text(selected?.title)}</h2>
              <p className="post">{text(selected?.content)}</p>
              <p>
                {text(
                  (selected?.source as Record<string, unknown>)?.displayName,
                )}{" "}
                · {date(selected?.publishedAt)}
              </p>
              {text(selected?.url).startsWith("https://arstechnica.com/") && (
                <a href={text(selected?.url)} target="_blank" rel="noreferrer">
                  Haberi aç
                </a>
              )}
              {user.role !== "VIEWER" && (
                <div className="actions">
                  <button
                    onClick={() =>
                      mutate("news/" + selected?.id, "PATCH", {
                        saved: !selected?.saved,
                      })
                    }
                  >
                    {selected?.saved ? "Kaydı kaldır" : "Kaydet"}
                  </button>
                  <button
                    onClick={() =>
                      mutate("news/" + selected?.id, "PATCH", {
                        status: "ARCHIVED",
                      })
                    }
                  >
                    Arşivle
                  </button>
                  <button
                    onClick={() =>
                      mutate("news/" + selected?.id, "PATCH", {
                        status: "IN_REVIEW",
                      })
                    }
                  >
                    İncelemeye al
                  </button>
                  <button disabled aria-describedby="summary-unavailable">
                    Haberi Özetle
                  </button>
                  <p id="summary-unavailable">
                    Uygun özetleme sağlayıcısı henüz yapılandırılmadı.
                  </p>
                </div>
              )}
            </>
          ) : (
            <Editor
              resource={resource}
              item={selected}
              readOnly={user.role === "VIEWER" || selected?.id === user.id}
              save={(body) =>
                mutate(
                  resource + (selected ? "/" + selected.id : ""),
                  selected ? "PATCH" : "POST",
                  body,
                )
              }
            />
          )}
        </Modal>
      )}
    </main>
  );
}

function Brand() {
  const [failed, setFailed] = useState(false);
  return failed ? (
    <>seisHaber</>
  ) : (
    <img
      src="/brand/seis-logo.svg"
      alt="SEIS"
      onError={() => setFailed(true)}
      style={{ maxWidth: 96, maxHeight: 32, filter: "invert(1)" }}
    />
  );
}
function FirstLogin() {
  const [error, setError] = useState("");
  return (
    <main className="login">
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await api(
              "auth/change-password",
              "POST",
              Object.fromEntries(new FormData(e.currentTarget)),
            );
            window.location.replace("/");
          } catch (err) {
            setError((err as Error).message);
          }
        }}
      >
        <h1>İlk girişte parolanızı değiştirin</h1>
        <p>Yeni parolanızla tekrar giriş yapmanız gerekecek.</p>
        <label>
          İlk parola
          <input
            name="currentPassword"
            type="password"
            autoComplete="current-password"
            required
          />
        </label>
        <label>
          Yeni parola
          <input
            name="newPassword"
            type="password"
            autoComplete="new-password"
            minLength={12}
            maxLength={128}
            required
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button className="primary">Parolayı kaydet</button>
        <button
          type="button"
          onClick={async () => {
            await api("auth/logout", "POST");
            window.location.reload();
          }}
        >
          Çıkış yap
        </button>
      </form>
    </main>
  );
}
