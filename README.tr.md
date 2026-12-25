# project-state

[![tests](https://github.com/caisergan/project-state/actions/workflows/test.yml/badge.svg)](https://github.com/caisergan/project-state/actions/workflows/test.yml)

[English](README.md) · **Türkçe**

**Claude Code** ve **Codex** için bir skill. Projenin nerede kaldığını hatırlar, böylece yeni oturum bunu öğrenmek için
projeyi baştan okumaz.

Her projenin içinde birkaç kısa not tutar: kod haritası, kararlar, tuzaklar ve işin nerede kaldığı. Yeni oturum bunların
küçük bir özetini ve notlar yazıldıktan sonra değişen dosyaların listesini yükler. Claude Code ile Codex aynı notları
kullanır, yani birinin bıraktığı yerden diğeri devam edebilir.

- **macOS, Linux ve Windows**'ta çalışır
- Yalnızca **Python 3.9+** ve **git** ister, ek paket gerekmez
- Notlar bilgisayarında kalır, commit'lerine girmez

## İçindekiler

- [Nasıl görünüyor](#nasıl-görünüyor)
- [Kurulum](#kurulum): [macOS ve Linux](#macos-ve-linux) · [Windows](#windows) · [ajanına kurdur](#ajanına-kurdur) · [elle](#elle-kurulum)
- [Kullanım](#kullanım)
- [Nasıl çalışıyor](#nasıl-çalışıyor)
- [Ne kadar kazandırıyor](#ne-kadar-kazandırıyor)
- [Güncelleme ve kaldırma](#güncelleme-ve-kaldırma)
- [Sorun giderme](#sorun-giderme)
- [Geliştirme](#geliştirme)

## Nasıl görünüyor

Yeni bir oturum açıp "nerede kalmıştık?" diye soruyorsun. Ajanın elinde zaten şu var:

```text
# shop
Online shop for a small bakery. TypeScript, Express, PostgreSQL.
On file, load with `find`: Run / test / build (2); Map (5: Orders, Accounts); Decisions (1); Traps (3)
## Now
Doing: order export (CSV done, PDF not started)
Next: PDF export in src/orders/export.ts, reuse buildRows()
Open: include cancelled orders? Not decided yet.
## Recent work
- 2026-12-25 03:49 [main f2ba931d3] Added CSV export to the orders page
## Since the last save
1 new commit(s):
  77c401d Fix totals in export
1 file(s) changed since (* = named in STATE.md, its line may be stale):
* src/orders/export.ts (modified)
```

Bir şeyin yerini bulmak için tek komut çalıştırır. Dosyaların tamamını açmak yerine ilgili notları ve tam satır
aralıklarını alır:

```text
$ state.py find export rows
- `src/orders/export.ts`: CSV export, `buildRows()`
Definitions:
src/orders/export.ts:3-6 export interface ExportRow {
src/orders/export.ts:8-11 export async function buildRows(from: Date): Promise<ExportRow[]> {
```

Başlıklar İngilizcedir, notların kendisi Türkçe olabilir.

## Kurulum

Gerekenler: [Python 3.9+](https://www.python.org/downloads/), [git](https://git-scm.com/downloads) (2.31 veya üstü) ve Claude
Code, Codex ya da ikisi birden.

### macOS ve Linux

```bash
git clone https://github.com/caisergan/project-state.git
cd project-state
python3 install.py --autoload
```

### Windows

PowerShell'de:

```powershell
git clone https://github.com/caisergan/project-state.git
cd project-state
python install.py --autoload
```

`python` bulunamazsa `py install.py --autoload` dene. O da olmazsa Python'u [python.org](https://www.python.org/downloads/)
adresinden kur ve **Add python.exe to PATH** kutusunu işaretle.

### Seçenekler

Kurucu, bilgisayarında bulduğu her ajan için kurulum yapar.

| Seçenek | Ne yapar |
|---|---|
| `--autoload` | Özeti her oturumun başında yükler. Önerilir. Bu olmadan ajanın önce skill'i çağırması gerekir. |
| `--claude` | Yalnızca Claude Code için kurar |
| `--codex` | Yalnızca Codex için kurar |
| `--claude --codex` | Biri bulunmasa bile ikisi için de kurar |
| `--uninstall` | Kurucunun eklediği her şeyi kaldırır |

### Bilgisayarında neyi değiştirir

| | Claude Code | Codex |
|---|---|---|
| Skill | `~/.claude/skills/project-state/` | `~/.agents/skills/project-state/` |
| `--autoload` ile | `~/.claude/settings.json` içinde bir `SessionStart` hook'u | `~/.codex/AGENTS.md` içinde işaretli bir bölüm |

Diğer ayarların olduğu gibi kalır. Bir dosya değiştirilmeden önce yanına yedeği alınır. `settings.json` okunamıyorsa kurucu
hiçbir şeyi değiştirmeden durur. `CLAUDE_CONFIG_DIR` ve `CODEX_HOME` dikkate alınır. Notu olmayan projelerde `--autoload`
hiçbir şey yazmaz.

### Ajanına kurdur

Bunu Claude Code'a veya Codex'e yapıştır:

```text
https://github.com/caisergan/project-state adresindeki project-state skill'ini kur.
Repoyu geçici bir klasöre klonla ve çalıştırmadan önce install.py dosyasını oku. Sonra --autoload ile
çalıştır (macOS ve Linux'ta python3, Windows'ta python veya py). Ev klasörüme yazacağı için gerekirse
benden izin iste. Çıktısını göster ve geçici klasörü sil. Henüz hiçbir projede kurulum yapma.
```

### Elle kurulum

macOS veya Linux'ta Claude Code için klasörü kendin kopyalayabilirsin:

```bash
mkdir -p ~/.claude/skills
cp -R skills/project-state ~/.claude/skills/
```

Codex ve Windows için kurucuyu kullan: doğru Python komutunu ve yolu skill'in içine o yazar.

## Kullanım

**1. Her projede bir kez kur.** Projede yeni bir oturum aç ve şunu yaz:

| Claude Code | Codex |
|---|---|
| `/project-state init` | `$project-state init` |

Ajan yaklaşık on önemli dosyayı okuyup ilk notları yazar. 336 dosyalık bir projede yaklaşık bir dakika sürdü.

**2. Her zamanki gibi çalış.** Geri döndüğünde "kaldığımız yerden devam" ya da "nerede kalmıştık?" demen yeterli.

**3. Kayıt kendiliğinden olur.** Ajana, projeyi değiştiren her işten sonra kaydetmesi söylenir. İstersen
`/project-state save` veya `$project-state save` ile sen de isteyebilirsin.

Notlar düz Markdown'dır, istediğin zaman okuyup düzeltebilirsin.

## Nasıl çalışıyor

Her şey projenin içindeki tek bir klasördedir:

```text
projen/
└── .project-state/
    ├── STATE.md         proje nedir, nasıl çalıştırılır, kod haritası, kararlar, tuzaklar (en fazla 80 satır)
    ├── LOG.md           biten her iş için bir satır
    ├── now/<branch>.md  yarım kalan iş, sıradaki adım, açık sorular (en fazla 12 satır)
    └── .gitignore       git'in bu klasörü görmezden gelmesini sağlar
```

- **Küçük başlangıç.** Yalnızca özet, güncel durum notu, son üç iş ve değişiklikler yüklenir. Uzun notlara gerektikçe
  bakılır.
- **Notların eskidiğini bilir.** Her kayıt, commit'i ve commit edilmemiş dosyaları da saklar. Sonraki oturum o zamandan beri
  neyin değiştiğini görür; haritada adı geçen dosyalar `*` ile işaretlenir. Git yoksa dosya tarihlerine bakar.
- **Branch ve worktree.** Her branch'in kendi durum notu vardır. Worktree'ler ana klasördeki notları ortak kullanır.
- **Kod haklıdır.** Ajana, not ile kod çelişirse koda güvenmesi ve notu düzeltmesi söylenir.

Ajan dört komut kullanır. Bunları `python3 <skill klasörü>/scripts/state.py` ile sen de çalıştırabilirsin:

| Komut | |
|---|---|
| `init` | Not klasörünü oluşturur ve projenin ana hatlarını yazdırır |
| `brief` | Özeti ve değişiklikleri yazdırır |
| `find <kelimeler>` | Notlarda ve kodda arar, `dosya:başlangıç-bitiş` olarak yanıt verir |
| `save --log "…" --note "…"` | Yapılan işi kaydeder ve notları güncel sayar |

### Başka bilgisayarda veya ekiple kullanmak

Notlar git'te olmadığı için `git clone` ile gelmez. `.project-state/` klasörünü diğer bilgisayardaki aynı projeye kopyala ya
da orada `init` çalıştır. Git üzerinden paylaşmak istersen `.project-state/.gitignore` dosyasını silip klasörü commit et.
Bunu yapmadan önce notları oku: proje hakkında yayımlamak istemediğin şeyler içerebilirler.

## Ne kadar kazandırıyor

336 dosyalık bir TypeScript projesinde, Claude Code ile ve `--autoload` açıkken ölçüldü:

| | Skill'siz | Skill'li |
|---|---|---|
| "Nerede kalmıştık?": okunan token | 20.343 | 548 |
| "Nerede kalmıştık?": araç çağrısı | 7 | 0 |
| "Nerede kalmıştık?": süre | 15 sn | 5 sn |
| "X için hangi dosyalar değişmeli?": okunan token, 4 oturum ortalaması | 43.400 | 38.200 |

Asıl kazanç, projeye geri dönerken. Kod değişikliklerinde kazanç küçüktür ve oturumdan oturuma değişir, çünkü ajanın
üzerinde çalıştığı kodu yine okuması gerekir. "Okunan token", her oturumun baştan yüklediği sabit kısmı içermez; bu ölçümde
yaklaşık 30.000 token'dı. "Nerede kalmıştık?" satırları birer oturuma dayanır, sayıları fikir verici olarak gör.

## Güncelleme ve kaldırma

```bash
cd project-state
git pull
python3 install.py --autoload      # Windows: python install.py --autoload
```

Kurulu skill'i değiştirdiysen senin sürümün önce bir yedek klasörüne taşınır.

```bash
python3 install.py --uninstall     # Windows: python install.py --uninstall
```

Bu komut skill'i, hook'u ve `AGENTS.md` bölümünü kaldırır. Projelerindeki notlar kalır. Onları da istemiyorsan projedeki
`.project-state/` klasörünü sil.

## Sorun giderme

**Skill görünmüyor.** Yeni bir oturum aç; skill'ler oturum başında okunur.

**Windows: "Python was not found".** Bu, Microsoft Store'un yer tutucusudur. Python'u python.org'dan **Add python.exe to
PATH** işaretli olarak kur, yeni bir terminal aç ve kurucuyu tekrar çalıştır.

**Python'u taşıdın veya yeniden kurdun.** Kurucuyu tekrar çalıştır. Python komutunu skill'in içine o yazar.

**Codex kaydetmek için izin istiyor.** Sandbox'ı yalnızca bulunduğu klasöre yazmasına izin verir. Worktree'de notlar ana
klasördedir, bu yüzden komutu onayla.

**Codex notları kendiliğinden yüklemiyor.** `~/.codex/AGENTS.override.md` varsa Codex `AGENTS.md` dosyasını okumaz. "Project
state" bölümünü o dosyaya kopyala.

**"That commit no longer exists".** Son kayıttan sonra git geçmişi değişmiş, örneğin rebase yapılmış. Bir sonraki kayıt bunu
düzeltir.

**Tarayıcıdaki ChatGPT.** Dosyalarını göremediği için skill orada çalışmaz.

## Geliştirme

```text
skills/project-state/
├── SKILL.md             ajanın okuduğu metin
├── references/init.md   yalnızca proje kurulurken okunur
└── scripts/state.py     brief, find, init, save
install.py               tüm sistemler ve ajanlar için kurucu
tests/                   macOS, Linux ve Windows'ta çalışır
```

```bash
python3 -m unittest discover -s tests
```

Windows'ta testler, kurulan komutları PowerShell'de ve Git Bash'te çalıştırır.

## Lisans

[MIT](LICENSE)
