# ZTRV pembayaran

Sistem memakai Hermes Telegram menuju Model Context Protocol (MCP) sebagai protokol pemanggilan alat lalu Zero-Trust Runtime Verifier (ZTRV) sebagai pemeriksa otorisasi dan Brick sandbox.
Docker Compose menjalankan satu Redis dan satu PostgreSQL beserta pembayaran serta callback dan Cloudflare Tunnel tanpa launcher tambahan.

## Struktur kode

Kode memakai pola Ports and Adapters versi ringan untuk memisahkan protokol dari alur aplikasi dan layanan luar.
Direktori `mcp/` memuat server Model Context Protocol beserta verifier dan komponen pembayaran.
Direktori `callback/` memuat layanan penerima notifikasi Brick yang berjalan sebagai service terpisah.
Direktori `shared/` memuat requirements beserta lockfile untuk image Python yang dipakai bersama oleh server MCP dan callback.
Direktori `postgres/` memuat Dockerfile PostgreSQL serta `init.sh` untuk menyiapkan role aplikasi dan tabel nonce beserta ekstensi kedaluwarsa.
`mcp/server.py` menjalankan aplikasi yang dirakit oleh `mcp/app.py` melalui lifespan FastMCP.
Direktori `mcp/transport/` menangani alat FastMCP beserta autentikasi dan konfirmasi serta endpoint `/verify`.
Direktori `mcp/services/` mengoordinasikan penerbitan mandat dan eksekusi pembayaran melalui dependensi yang diberikan saat pembuatan layanan.
Direktori `mcp/integrations/` memisahkan klien Brick dari penyimpanan bukti callback pada SQLite.
Direktori `mcp/registry/` menyediakan kontrak konsumsi nonce beserta implementasi Redis dan PostgreSQL.
`mcp/verifier.py` mempertahankan urutan pemeriksaan mandat dan menerima registry yang diberikan melalui parameter untuk pengujian terisolasi.
Skrip pengujian beban berada pada `pengujian/pilot/` untuk *pilot study* dan `pengujian/main/` untuk pengujian utama di luar direktori aplikasi.

## Menyiapkan komputer baru

Operator membutuhkan Docker Desktop atau Docker Engine dengan Compose yang mendukung `env_file.format: raw` serta Python 3 untuk menjalankan seeder SQLite.
Perintah persiapan berikut dijalankan dari direktori `ztrv` melalui Bash.
Operator menyalin contoh konfigurasi hanya apabila `.env` komponen belum tersedia agar kredensial yang sudah diisi tidak tertimpa.

```bash
test -f mcp/.env || cp mcp/.env.example mcp/.env
test -f callback/.env || cp callback/.env.example callback/.env
test -f postgres/.env || cp postgres/.env.example postgres/.env
```

Operator mengisi `BRICK_CLIENT_ID` serta `BRICK_CLIENT_SECRET` dan `MANDATE_SIGNING_KEY` beserta `MCP_TOKEN` pada `mcp/.env` dengan nilai miliknya sendiri.
Kunci mandat harus berisi minimal 32 byte dan `MCP_TOKEN` berisi token layanan asli yang sama dengan token pada klien MCP.
Operator menyimpan token layanan pada konfigurasi lokal tanpa memasukkannya ke Git atau log pengujian.
Operator mengisi `POSTGRES_PASSWORD` pada `postgres/.env` serta menyamakan `POSTGRES_APP_PASSWORD` pada `postgres/.env` dan `mcp/.env`.
Contoh PostgreSQL menetapkan `PGDATA=/var/lib/postgresql/data` di dalam volume `postgres-data` yang dipasang pada `/var/lib/postgresql`.
Skrip `postgres/init.sh` hanya dijalankan oleh image PostgreSQL saat volume masih kosong sehingga perubahan kata sandi pada `.env` tidak otomatis mengganti kata sandi dalam volume lama.
Operator tidak menghapus volume lama untuk memperbaiki konfigurasi tanpa memastikan kebutuhan pemulihan datanya.

Compose menggunakan `LOCALAPPDATA` sebagai direktori dasar data lokal dan token Cloudflare.
Pada Windows variabel tersebut sudah tersedia dalam lingkungan pengguna.
Pada Linux atau macOS operator menetapkan direktori absolut yang dapat diakses Docker melalui perintah berikut.

```bash
export LOCALAPPDATA="$HOME/.local/share"
```

Operator menyiapkan SQLite callback dan volume Redis sebelum peluncuran pertama melalui perintah berikut.
Perintah `python` dapat diganti dengan `python3` apabila interpreter tersedia dengan nama tersebut.

```bash
mkdir -p "$LOCALAPPDATA/ztrv"
python shared/seeder.py --callbacks "$LOCALAPPDATA/ztrv/callbacks.sqlite"
docker volume create ztrv-local-nonce-data
```

Operator memasukkan token tunnel Cloudflare miliknya ke `$LOCALAPPDATA/ztrv/cloudflared-token.txt` tanpa memasukkannya ke Git.
Token harus berasal dari tunnel yang telah diarahkan menuju `http://127.0.0.1:18001` untuk callback pada hostname milik operator.
Operator mendaftarkan alamat callback publik beserta `CALLBACK_PATH` pada dashboard Brick miliknya.
Hostname `brick-callback.jagoandocker.web.id` pada contoh merupakan deployment pemilik dan bukan hostname yang otomatis dimiliki pengguna lain.
Konfigurasi callback hanya membutuhkan `CALLBACK_DB_PATH` dan `CALLBACK_PATH` tanpa kredensial Brick atau kunci mandat.
Compose mengganti lokasi SQLite menjadi `/data/callbacks.sqlite` dalam container tetapi menggunakan file host yang disiapkan di atas.
Setelah semua nilai wajib tersedia operator menjalankan perintah peluncuran pada bagian berikut.

## Seeder SQLite

Repositori menyertakan `mcp/banks.sqlite` untuk pencarian bank langsung dan `mcp/banks.sql` sebagai sumber pemulihan skema serta 141 data bank beserta metadata asal.
Skrip `shared/seeder.py` membentuk SQLite bank dari SQL apabila file tujuan belum ada dan menyiapkan tabel `receipts` kosong apabila argumen `--callbacks` diberikan.
Seeder mempertahankan file bank yang sudah ada dan tidak menghapus atau menambahkan receipt contoh pada SQLite callback.
Pemanggilan ulang mempertahankan data callback yang sudah tersimpan.
Operator dapat memulihkan file bank yang hilang melalui perintah berikut dari direktori `ztrv`.

```bash
python shared/seeder.py
```

Operator dapat memeriksa pemulihan pada lokasi lain tanpa mengganti snapshot aktif melalui opsi `--banks <FILE_TUJUAN>`.
Perubahan sumber bank harus diselaraskan pada SQL dan SQLite serta diverifikasi terhadap sumber resmi sebelum diserahkan.
SQLite bank disertakan dalam image aplikasi tetapi SQLite callback tetap berada di luar image sebagai data lokal yang dipasang melalui bind mount.

## Menjalankan aplikasi

Jalankan perintah berikut dari direktori `ztrv` setelah Docker Desktop aktif.

```bash
docker compose up -d --build --wait
```

Hentikan seluruh layanan dengan perintah berikut tanpa menghapus data.

```bash
docker compose down
```

Konfigurasi server Model Context Protocol (MCP) serta kredensial Brick berada pada `ztrv/mcp/.env` dengan field mengikuti `ztrv/mcp/.env.example`.
Konfigurasi callback berada pada `ztrv/callback/.env` dan hanya memuat lokasi penyimpanan serta path penerima.
Konfigurasi PostgreSQL berada pada `ztrv/postgres/.env` dengan field mengikuti contoh komponen tersebut.
Docker Compose memuat `.env` dalam format raw agar karakter khusus pada kredensial tidak diinterpolasi.
Token tunnel tetap berada pada `%LOCALAPPDATA%/ztrv/cloudflared-token.txt` tanpa dipindahkan ke repositori.
Callback tersimpan pada `callbacks.sqlite` di direktori tersebut dan registry menggunakan volume lama `ztrv-local-nonce-data`.
Server pembayaran tetap memakai `http://127.0.0.1:18000/mcp` sehingga konfigurasi Hermes tidak berubah.
Cloudflare hanya memublikasikan callback pada `brick-callback.jagoandocker.web.id` dan tidak memublikasikan pembayaran atau Redis.
Gateway Hermes existing tetap berjalan terpisah agar peluncuran aplikasi tidak menggandakan bot Telegram.

## Memilih registry

Ubah `REGISTRY_BACKEND=redis` atau `REGISTRY_BACKEND=postgresql` pada `ztrv/mcp/.env` lalu jalankan kembali perintah Compose.
Kedua penyimpanan berjalan tanpa replica dan verifier memakai satu backend yang dipilih.
Kredensial administrator PostgreSQL tersimpan pada `ztrv/postgres/.env` dan tidak dilacak Git.
Kredensial role aplikasi `ztrv_registry` berada pada konfigurasi PostgreSQL dan server MCP karena kedua komponen membutuhkan kata sandi yang sama tanpa hak superuser.
Redis dan PostgreSQL memakai konfigurasi bawaan produk kecuali interval pembersihan PostgreSQL 60 menit yang ditetapkan pemilik.
Pergantian backend tidak memindahkan penanda nonce yang sudah dikonsumsi.
Identitas backend ikut diikat pada konteks mandat sehingga mandat lama ditolak ketika backend berubah.
Hentikan layanan dan tunggu lebih lama daripada NONCE_WINDOW_SECONDS sebelum mengganti backend agar mandat lama tidak digunakan pada registry kosong.

## Kontrak

Verifier memeriksa tanda tangan lalu umur sejak `iat` kemudian konteks dan konsumsi atomik sebelum menerima mandat.
Operator umur `>` dan jendela penuh `SET NX EX` mengikuti Algorithm 1 Lan pada halaman 6.
PostgreSQL memakai satu `INSERT ... ON CONFLICT (nonce) DO NOTHING RETURNING true` pada kunci nonce unik.
Ekstensi `pg_ttl_index` 3.0.0 memeriksa baris kedaluwarsa setiap 60 menit tanpa task pembersihan Python.
Masa simpan nonce tetap 60 detik dan interval pemeriksaan bukan jaminan penghapusan tepat pada waktu kedaluwarsa.
Redis 8.8.4 menggunakan `SET NX EX` dengan masa simpan penuh sejak konsumsi.
Verifier mengembalikan `registry_latency_ms` yang mengukur hanya operasi konsumsi registry pada `/verify` yang terautentikasi.
Endpoint `/verify` tidak mengirim pembayaran dan tidak menerbitkan mandat sehingga pengujian memakai mandate yang disiapkan di luar waktu pengukuran.
Verifier memakai waktu tanpa pembulatan dan memeriksa masa berlaku kembali setelah operasi registry serta sebelum pengiriman pembayaran.
Konteks mengikat agen terautentikasi serta host Brick dan tindakan beserta atribut pembayaran.
Lima alat tersedia sebagai `find_bank_code` serta `request_payment_authorization` dan `execute_payment` beserta `get_payment_status` dan `get_transfer_proof`.
Snapshot bank memuat 141 tujuan Regular pada tabel `banks` di `mcp/banks.sqlite` dengan sumber serta hash asal pada tabel `metadata`.
Pemanggil Brick tidak mengulang POST saat hasil tidak diketahui dan pemeriksaan status memakai referensi awal.
Callback disimpan sebagai bukti penerimaan dan bukan acuan keputusan pembayaran.
Server menunggu callback hingga 10 detik lalu membaca status pada Brick dengan referensi awal sebelum mengirim hasil pembayaran.
Telegram memakai tampilan persetujuan bawaan Hermes pada rincian pembayaran sebelum server menerbitkan mandat.
Pembatalan atau batas waktu maupun klien tanpa dukungan konfirmasi tidak menghasilkan mandat.

Profil Hermes `payments` memakai `mcp_servers.ztrv.protocol=legacy` dengan batas waktu 360 detik agar konfirmasi dapat menunggu jawaban pengguna.
Server memakai sambungan MCP bersesi dengan aliran pesan karena mode stateless tidak menyediakan jalur balik jawaban konfirmasi.
Status `accepted` bukan bukti dana diterima dan sandbox tidak memindahkan dana nyata.

## Pengujian: alamat dan port

Pengujian registry mengirim *request* langsung ke `/verify` tanpa menjalankan pembayaran pada Brick.
Pengujian alur pembayaran memanggil lima alat MCP melalui `/mcp` dengan konfirmasi manusia sebelum penerbitan mandat.
URL adalah Uniform Resource Locator yang menunjukkan alamat layanan.
HTTP adalah Hypertext Transfer Protocol yang membawa *request* dan *response* layanan.
HTTPS adalah HTTP Secure yang melindungi sambungan dengan enkripsi.
TCP adalah Transmission Control Protocol yang digunakan sambungan port layanan.

| Layanan | Alamat dari Windows | Alamat di Docker Compose | Fungsi dan batas akses |
|---|---|---|---|
| Verifier | `http://127.0.0.1:18000/verify` | `http://payment:18000/verify` | Pemanggil mengirim `POST` terautentikasi untuk menguji konsumsi *nonce*. |
| MCP pembayaran | `http://127.0.0.1:18000/mcp` | `http://payment:18000/mcp` | Hermes memanggil alat melalui sambungan MCP bersesi. |
| Redis | `redis://127.0.0.1:16379/0` | `redis://redis:6379/0` | Registry memakai protokol Redis pada port TCP `6379` dan bukan HTTP. |
| PostgreSQL | Compose tidak membuka port PostgreSQL ke Windows. | Host `postgres` memakai port TCP `5432` dan *database* `ztrv`. | Registry memakai protokol PostgreSQL melalui role `ztrv_registry`. |
| Callback lokal | Compose tidak membuka port callback ke Windows. | Proses callback mendengarkan `127.0.0.1:18001` pada ruang jaringan layanan `callback`. | Cloudflare Tunnel memakai ruang jaringan yang sama melalui `network_mode: service:callback`. |
| Callback publik | `https://brick-callback.jagoandocker.web.id/<CALLBACK_PATH>` | Tunnel meneruskan *request* ke layanan callback. | HTTPS memakai port `443` dan path mengikuti konfigurasi `CALLBACK_PATH`. |
| Metrik tunnel | Windows tidak dapat mengakses port tersebut melalui pemetaan Compose. | Tunnel mendengarkan `127.0.0.1:18002` pada ruang jaringan layanan `callback`. | Port tersebut bukan alamat pengujian verifier. |
| Brick sandbox | `https://sandbox.onebrick.io` | Server pembayaran mengakses alamat yang sama. | HTTPS memakai port `443` untuk validasi penerima dan pembayaran serta pemeriksaan status. |

Operator mengganti `<CALLBACK_PATH>` dengan path yang dikonfigurasi tanpa menambahkan garis miring ganda.
Kode memakai `/brick/callback` apabila `CALLBACK_PATH` kosong sehingga alamat bawaannya adalah `https://brick-callback.jagoandocker.web.id/brick/callback`.
Alamat `127.0.0.1` menunjuk perangkat atau container tempat pemanggil berjalan dan bukan komputer lain.
Port pembayaran dan Redis hanya terikat ke Windows lokal sehingga pengujian dari perangkat lain tidak memakai alamat tersebut secara langsung.

## Pengujian: persiapan dan autentikasi

Operator menjalankan perintah Compose dari direktori `ztrv` untuk menyiapkan layanan.
Perintah berikut memeriksa status layanan dan keterjangkauan verifier tanpa membaca kredensial.
Contoh perintah dalam panduan memakai Bash pada Git Bash dan bukan PowerShell.

```bash
docker compose ps
curl -i -X POST http://127.0.0.1:18000/verify \
  -H 'Content-Type: application/json' \
  --data '{}'
```

Server mengembalikan HTTP `401` dengan *response* berikut karena *request* belum membawa token.

```json
{"decision":"unauthorized"}
```

Pemanggil memakai token layanan MCP yang sudah diotorisasi pada setiap *request* pengujian.
Server membandingkan token Bearer secara langsung dengan token asli pada `MCP_TOKEN` tanpa menghitung *hash* token layanan.
Pemanggil memakai token yang sama dengan nilai `MCP_TOKEN` pada server.
Konfigurasi lama yang masih memakai `MCP_TOKEN_SHA256` harus diganti dengan `MCP_TOKEN` yang berisi token asli dari klien yang sudah terhubung.
Operator menyediakan token asli melalui variabel lingkungan `TOKEN` tanpa menulisnya ke README atau Git maupun log pengujian.
Token yang diterima server mengikat pemanggil ke identitas `AGENT_ID` dengan nilai bawaan `telegram-payment-agent`.

```http
Authorization: Bearer <TOKEN_LAYANAN_MCP>
Content-Type: application/json
```

Operator tidak memakai token Brick atau kunci penandatanganan mandat sebagai pengganti token layanan MCP.
Contoh dengan `<...>` menunjukkan nilai yang harus diganti dan bukan data siap kirim.
Semua contoh *response* di bawah menjelaskan bentuk kontrak kode dan bukan hasil pembayaran nyata atau angka pengukuran.

## Pengujian: kontrak POST /verify

Pemanggil mengirim `POST http://127.0.0.1:18000/verify` dengan tepat lima atribut pada *payload* JSON.
JSON adalah JavaScript Object Notation yang digunakan untuk menyusun data *request* dan *response*.
Server menolak atribut tambahan maupun atribut yang hilang dengan HTTP `400`.

| Atribut | Tipe dan contoh | Syarat yang diperiksa kode |
|---|---|---|
| `nonce` | Pemanggil mengirim string `<MANDAT_BERTANDA_TANGAN>`. | Verifier menerima mandat lengkap dengan panjang `1` sampai `4096` karakter dan bukan nilai `jti` saja. |
| `transaction_id` | Pemanggil mengirim string `demo-0123456789abcdef`. | Nilai harus sama dengan `transaction_id` dari penerbitan mandat dan klaim `tid`. |
| `amount` | Pemanggil mengirim bilangan bulat `10000`. | Nominal minimal bernilai `10000` rupiah dan harus sama dengan nominal otorisasi. |
| `bank_code` | Pemanggil mengirim string `BCA`. | Kode memakai `1` sampai `64` karakter dengan pola `[A-Z0-9_]{1,64}` dan harus sama dengan kode otorisasi. |
| `destination` | Pemanggil mengirim string `1234567890`. | Rekening memakai `1` sampai `32` digit dengan pola `[0-9]{1,32}` dan harus sama dengan tujuan otorisasi. |

Pemanggil tidak mengirim `amount` sebagai string atau bilangan desimal maupun boolean.
Pemanggil mempertahankan `destination` sebagai string agar angka nol pada awal rekening tidak hilang.
Pola rekening pada verifier hanya memeriksa format dan bukan keberadaan rekening pada Brick.

```json
{
  "nonce": "<MANDAT_BERTANDA_TANGAN>",
  "transaction_id": "<TRANSACTION_ID_DARI_PENERBITAN>",
  "amount": 10000,
  "bank_code": "BCA",
  "destination": "1234567890"
}
```

Operator menyimpan *payload* lengkap pada `pengujian/pilot/mandate.json` sebelum pengukuran dengan mengganti kedua placeholder dari satu penerbitan mandat yang sama.
Operator menjaga *file* mandat di luar Git karena *file* tersebut membawa otorisasi yang masih dapat dipakai selama masa berlaku.
Pemanggil mengirim *file* tersebut dari akar proyek dengan perintah berikut.

```bash
curl -i -X POST http://127.0.0.1:18000/verify \
  -H "Authorization: Bearer ${TOKEN:?TOKEN belum tersedia}" \
  -H 'Content-Type: application/json' \
  --data-binary @pengujian/pilot/mandate.json
```

Verifier menerbitkan mandat sebagai JSON Web Token (JWT) atau token JSON bertanda tangan dengan algoritme HS256 atau HMAC-SHA256 yang memakai kunci bersama.
HMAC adalah Hash-based Message Authentication Code yang memeriksa keaslian pesan dengan kunci tersebut.
Klaim `jti` membawa pengenal *nonce* berupa `32` karakter heksadesimal dan klaim `tid` membawa pengenal transaksi.
Klaim `ctx` membawa hash konteks berupa `64` karakter heksadesimal yang mengikat transaksi serta agen dan layanan Brick beserta tindakan serta pilihan registry dan atribut pembayaran.
Klaim `iat` mencatat waktu penerbitan dalam detik Unix dan klaim `exp` mencatat batas masa berlaku.
Server tidak menyediakan alamat HTTP `/issue` untuk menerbitkan mandat.

### Menyiapkan mandat tanpa memasukkan penerbitan ke pengukuran

Alur normal memperoleh mandat dari `request_payment_authorization` setelah penerima terverifikasi dan pengguna memberikan konfirmasi melalui Hermes.
Operator dapat menyiapkan mandat khusus pengujian registry melalui fungsi internal `verifier.issue_nonce` di container pembayaran yang sedang aktif.
Cara internal melewati pemeriksaan penerima dan konfirmasi manusia sehingga operator hanya memakainya untuk `/verify` dan bukan untuk `execute_payment`.
Perintah berikut memakai konfigurasi aktif container tanpa mencetak kunci penandatanganan ke terminal.

```bash
# Jalankan dari akar proyek dengan Bash.
docker compose -f ztrv/docker-compose.yml exec -T payment \
  python -c 'import asyncio,json,verifier; print(json.dumps(asyncio.run(verifier.issue_nonce(10000,"BCA","1234567890"))))' \
  > pengujian/pilot/issued.json
```

Fungsi mengembalikan empat atribut berikut dengan nilai yang dibuat saat eksekusi.
ISO 8601 adalah standar penulisan waktu yang digunakan pada `expires_at` dengan selisih zona waktu `+07:00`.

```json
{
  "transaction_id": "<TRANSACTION_ID_BARU>",
  "nonce": "<JWT_BARU>",
  "expires_at": "<WAKTU_ISO_8601_DENGAN_OFFSET_+07:00>",
  "window_seconds": 60
}
```

Operator mengubah hasil penerbitan menjadi *payload* lima atribut melalui perintah berikut dari akar proyek.
Perintah memakai nominal dan tujuan yang sama dengan perintah penerbitan.

```bash
python -c 'import json,pathlib; p=pathlib.Path("pengujian/pilot"); d=json.loads((p/"issued.json").read_text(encoding="utf-8")); v={k:d[k] for k in ("nonce","transaction_id")}; v.update(amount=10000,bank_code="BCA",destination="1234567890"); (p/"mandate.json").write_text(json.dumps(v),encoding="utf-8")'
```

Operator mengirim mandat segera setelah persiapan karena konfigurasi bawaan membatasi umur mandat menjadi `60` detik.
Operator tidak mengirim *request* pemanasan dengan mandat yang akan dipakai untuk pengukuran karena verifier akan mengonsumsinya.

### Membaca response verifier

Server mengembalikan keputusan verifikasi pada atribut `decision` meskipun HTTP bernilai `200`.
Pemanggil tidak memakai HTTP `200` saja sebagai bukti keberhasilan konsumsi pertama.

| HTTP | `decision` | Arti dan bentuk *response* |
|---|---|---|
| `401` | `unauthorized` | Server menolak token yang hilang atau salah dan mengembalikan `{"decision":"unauthorized"}`. |
| `400` | `invalid_request` | Server menolak JSON rusak atau objek dengan atribut yang tidak tepat dan mengembalikan `{"decision":"invalid_request"}`. |
| `200` | `unknown` | Verifier menolak token rusak atau tanda tangan salah maupun klaim tidak valid atau transaksi yang tidak cocok. |
| `200` | `expired` | Verifier menolak mandat yang melewati batas umur atau batas `exp`. |
| `200` | `context_mismatch` | Verifier menolak format pembayaran yang salah atau atribut pembayaran yang tidak cocok dengan hash konteks. |
| `200` | `accepted` | Registry berhasil memasang penanda pertama dan verifier masih menerima masa berlaku setelah operasi registry. |
| `200` | `consumed` | Registry menemukan penanda yang sudah ada sehingga verifier menolak pemakaian ulang. |
| `200` | `registry_unavailable` | Verifier menolak otorisasi karena operasi registry gagal dan tidak mengirim pembayaran. |

Keputusan sebelum operasi registry tidak membawa `registry_latency_ms`.
Keputusan setelah percobaan operasi registry membawa `registry_latency_ms` sebagai bilangan waktu dalam milidetik.
Keputusan `expired` dapat membawa atribut waktu apabila mandat baru kedaluwarsa setelah operasi registry.
Contoh berikut memakai placeholder angka agar pembaca tidak menganggapnya sebagai hasil pengukuran.

```text
Konsumsi pertama: HTTP 200
{"decision":"accepted","registry_latency_ms":<ANGKA_HASIL_OPERASI>}

Pemakaian ulang: HTTP 200
{"decision":"consumed","registry_latency_ms":<ANGKA_HASIL_OPERASI>}

Konteks berubah: HTTP 200
{"decision":"context_mismatch"}

Registry gagal: HTTP 200
{"decision":"registry_unavailable","registry_latency_ms":<ANGKA_HASIL_OPERASI>}
```

Angka `registry_latency_ms` mencakup waktu menunggu sambungan registry dan operasi konsumsi melalui klien registry.
Angka tersebut tidak mencakup seluruh perjalanan HTTP atau verifikasi tanda tangan maupun pembayaran dan callback.
Endpoint `/verify` tidak mengembalikan `authorization_expires_at` dan tidak mengembalikan atribut `payment`.
Konsumsi yang berhasil melalui `/verify` membuat mandat yang sama tidak dapat dipakai lagi untuk pembayaran.

## Pengujian: skenario registry dan pengukuran

Operator menjalankan skenario berikut dengan mandat baru untuk setiap skenario yang membutuhkan konsumsi pertama.

| Skenario | *Request* yang dikirim | Hasil yang diperiksa |
|---|---|---|
| Konsumsi pertama | Pemanggil mengirim satu *payload* valid dengan mandat baru. | Verifier mengembalikan satu `accepted` beserta `registry_latency_ms`. |
| Pemakaian ulang berurutan | Pemanggil mengirim *payload* identik dua kali sebelum mandat kedaluwarsa. | Verifier mengembalikan `accepted` pada pemanggilan pertama dan `consumed` pada pemanggilan kedua. |
| Persaingan satu mandat | Pemanggil mengirim *payload* identik secara bersamaan pada level konkurensi yang dipilih. | Verifier mengembalikan tepat satu `accepted` dan seluruh sisanya `consumed` apabila semua *request* valid selesai dalam masa berlaku dan registry tersedia. |
| Mandat berbeda | Pemanggil mengirim mandat unik untuk setiap *request* dengan konteks yang sesuai. | Verifier dapat menerima seluruh mandat karena skenario tidak memperebutkan satu penanda. |
| Nominal berubah | Pemanggil mengubah `amount` dari `10000` menjadi `10001` tanpa menerbitkan mandat baru. | Verifier mengembalikan `context_mismatch` tanpa konsumsi registry. |
| Bank atau tujuan berubah | Pemanggil mengubah `bank_code` atau `destination` tanpa menerbitkan mandat baru. | Verifier mengembalikan `context_mismatch` tanpa konsumsi registry. |
| Transaksi berubah | Pemanggil mengubah `transaction_id` tanpa mengubah mandat. | Verifier mengembalikan `unknown` tanpa konsumsi registry. |
| Mandat kedaluwarsa | Pemanggil menunggu lebih lama daripada `NONCE_WINDOW_SECONDS` sebelum mengirim mandat. | Verifier mengembalikan `expired` tanpa konsumsi registry apabila masa berlaku sudah habis sebelum operasi. |
| Token layanan salah | Pemanggil mengirim token Bearer yang bukan token layanan terotorisasi. | Server mengembalikan HTTP `401` dan `unauthorized`. |
| Struktur salah | Pemanggil menghapus `destination` atau menambahkan atribut lain pada objek. | Server mengembalikan HTTP `400` dan `invalid_request`. |
| Registry tidak tersedia | Operator menghentikan registry aktif pada lingkungan pengujian khusus lalu mengirim mandat valid yang masih baru. | Verifier mengembalikan `registry_unavailable` apabila kegagalan terjadi pada operasi konsumsi dan bukan saat startup server. |

Skrip `pengujian/pilot/pilot.js` memakai k6 sebagai alat pengirim beban dengan `per-vu-iterations` yang memberi satu iterasi kepada setiap Virtual User (VU) atau pengguna virtual.
Skrip membaca satu `mandate.json` untuk seluruh pengguna virtual sehingga pilot menguji persaingan satu mandat dan bukan banyak mandat unik.
Variabel `LEVEL` menentukan jumlah pengguna virtual dan `maxDuration` membatasi durasi skenario menjadi `30s`.
Operator menjalankan contoh berikut dari direktori `pengujian/pilot` setelah k6 tersedia dan mandat baru telah disiapkan.

```bash
LEVEL=10 TOKEN="${TOKEN:?TOKEN belum tersedia}" k6 run pilot.js
```

Skrip mengirim `POST http://127.0.0.1:18000/verify` dengan Bearer token dan *payload* dari `mandate.json`.
Metrik `accepted` dan `consumed` masing-masing menghitung keputusan `accepted` serta `consumed`, dan metrik `registry_latency_ms` merekam atribut waktu dari *response*.
Operator memeriksa seluruh keputusan beserta error transport sebelum menyatakan skenario lolos karena skrip belum memasang ambang kelulusan otomatis pada k6.
Operator tidak memasukkan *response* tanpa `registry_latency_ms` sebagai angka nol pada ringkasan waktu registry.
Operator mencatat pilihan registry serta level konkurensi dan jumlah pengulangan beserta keputusan serta error dan distribusi waktu untuk setiap putaran.
Pilot tersebut tidak menetapkan jumlah pengulangan atau daftar level eksperimen akhir.

### Membandingkan Redis dan PostgreSQL

Operator memakai *payload* serta level konkurensi dan cara pengukuran yang sama pada kedua registry.
Operator menerbitkan mandat baru setelah setiap pergantian registry karena konteks mandat mengikat `REGISTRY_BACKEND`.
Operator menghentikan pembayaran lalu menunggu lebih lama daripada jendela mandat sebelum mengganti registry.
Contoh berikut memakai jendela bawaan `60` detik dan menjalankan perintah dari direktori `ztrv`.

```bash
docker compose stop payment
sleep 61
# Ubah REGISTRY_BACKEND pada ztrv/mcp/.env menjadi redis atau postgresql.
docker compose up -d --build --wait
docker compose ps
```

Operator menyesuaikan waktu tunggu apabila `NONCE_WINDOW_SECONDS` berbeda dari nilai bawaan.
Operator tidak menghapus volume registry untuk memaksa mandat lama diterima kembali.
Redis memasang key `nonce:<jti>` dengan nilai `1` melalui `SET NX EX` selama jendela penuh sejak konsumsi pertama.
PostgreSQL memasang baris `nonce_registry` melalui `INSERT ... ON CONFLICT (nonce) DO NOTHING RETURNING true` dengan batas `expires_at` sejak konsumsi pertama.
Ekstensi PostgreSQL memeriksa penghapusan setiap 60 menit sehingga waktu pemeriksaan bukan jaminan penghapusan tepat saat kedaluwarsa.

## Pembaruan adapter konfirmasi Telegram

Perbaikan adapter Telegram berada pada instalasi Hermes dan bukan image Docker sehingga restart Compose tidak memuat ulang perbaikan tersebut.
Operator harus memuat ulang gateway dari terminal terpisah sesudah perubahan adapter pada Hermes.
Reset percakapan hanya membuang riwayat percakapan dan tidak memuat ulang adapter Python.

## Pengujian: request MCP dan alur pembayaran

Pemanggil tidak mengakses `/find_bank_code` atau `/execute_payment` sebagai endpoint HTTP terpisah.
Pemanggil mengirim metode `tools/call` ke `/mcp` dengan nama alat dan argumen pada pesan JSON-RPC atau JSON Remote Procedure Call yang memanggil prosedur jarak jauh.
Klien menginisialisasi *session* sebelum memanggil alat dan mempertahankan header `Mcp-Session-Id` yang dikembalikan server.
Klien mengirim header `Accept: application/json, text/event-stream` serta Bearer token pada sambungan MCP.
Server dapat mengirim Server-Sent Events (SSE) atau aliran peristiwa dari server karena aplikasi memakai `json_response=False` dan bukan *response* JSON tunggal pada setiap pemanggilan.
Klien MCP menangani inisialisasi dan versi protokol serta notifikasi dan jawaban konfirmasi sehingga Hermes menjadi pemanggil alur pembayaran yang tersedia pada ztrv.
Potongan berikut hanya menunjukkan isi pesan `tools/call` setelah inisialisasi dan bukan perintah HTTP satu langkah yang menggantikan klien MCP.

### 1. Mencari kode bank

Pemanggil mencari kode bank dengan pesan berikut.

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"find_bank_code","arguments":{"bank_name":"bca"}}}
```

Alat mengembalikan daftar yang setiap elemennya memuat `bank_name` dan `bank_code` beserta `aliases`.
Pencarian `bca` pada snapshot menghasilkan empat tujuan berikut tanpa mengirim *request* ke Brick.

```json
[
  {"bank_name":"BCA VA","bank_code":"BCA_VA","aliases":""},
  {"bank_name":"BCA","bank_code":"BCA","aliases":""},
  {"bank_name":"BCA Digital","bank_code":"BCA_DIGITAL","aliases":"PT Bank Royal Indonesia"},
  {"bank_name":"BCA Syariah","bank_code":"BCA_SYR","aliases":"PT Bank Rabobank International Indonesia"}
]
```

Alat mengembalikan daftar kosong apabila nama kosong atau pencarian tidak menemukan kecocokan.
Klien membaca hasil alat dari pembungkus *response* MCP dan bukan menganggap daftar tersebut sebagai seluruh *response* JSON-RPC.

### 2. Meminta otorisasi pembayaran

Pemanggil memakai rekening sandbox yang benar-benar dapat diverifikasi oleh Brick pada pesan berikut.
Nomor `1234567890` pada contoh hanya menunjukkan format dan bukan rekening sandbox yang telah dibuktikan valid.

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"request_payment_authorization","arguments":{"amount":10000,"bank_code":"BCA","destination":"1234567890"}}}
```

Server memvalidasi rekening pada Brick lalu menampilkan judul `Konfirmasi Pembayaran` beserta nominal dan bank serta rekening dan nama penerima.
Antarmuka pengguna menampilkan layanan pembayaran biasa tanpa nama mekanisme internal atau nama server.
Hermes menyampaikan permintaan konfirmasi melalui mekanisme *elicitation* MCP dan mengirim jawaban pengguna melalui *session* yang sama.
Jawaban pembatalan menghasilkan `{"decision":"cancelled"}` dan ketiadaan dukungan konfirmasi menghasilkan `{"decision":"confirmation_unavailable"}`.
Penerima yang tidak terverifikasi menghasilkan `{"decision":"recipient_unverified","reason":"UNKNOWN"}` pada jalur pemeriksaan yang tersedia.
Persetujuan yang diterima menghasilkan objek penerbitan berisi `transaction_id` dan `nonce` beserta `expires_at` serta `window_seconds` seperti kontrak persiapan mandat.
Pemanggil tidak memperoleh mandat dari jalur pembatalan atau konfirmasi yang tidak tersedia.

### 3. Menjalankan pembayaran

Pemanggil memakai mandat yang belum dikonsumsi dengan atribut pembayaran yang identik pada pesan berikut.

```json
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"execute_payment","arguments":{"transaction_id":"<TRANSACTION_ID_DARI_OTORISASI>","nonce":"<JWT_DARI_OTORISASI>","amount":10000,"bank_code":"BCA","destination":"1234567890"}}}
```

Verifier yang menolak mandat menghasilkan keputusan penolakan beserta `payment: null` tanpa mengirim pembayaran.
Contoh berikut menunjukkan penolakan pemakaian ulang dengan angka waktu yang tetap menjadi placeholder.

```text
{"decision":"consumed","registry_latency_ms":<ANGKA_HASIL_OPERASI>,"payment":null}
```

Verifier yang menerima mandat menjalankan pemeriksaan penerima lagi lalu mengirim pembayaran jika pemeriksaan berhasil dan otorisasi masih berlaku.
Hasil pembayaran yang telah dikenali memakai bentuk berikut dengan nilai dari Brick.

```text
{
  "decision":"accepted",
  "registry_latency_ms":<ANGKA_HASIL_OPERASI>,
  "payment":{
    "status":"<processing|completed|failed>",
    "gateway_id":"<PENGENAL_TRANSAKSI_BRICK>",
    "http_status":200,
    "reference_id":"<TRANSACTION_ID_DARI_OTORISASI>"
  }
}
```

Apabila `payment.status` bernilai `completed`, objek hasil turut memuat atribut `receipt` berisi `{"status":"available","format":"image/png"}` saat bukti transfer berhasil dirender atau `{"status":"unavailable"}` saat pengunduhan bukti gagal.
Status `unknown` menunjukkan hasil yang belum dapat dipastikan dan dapat membawa `reason` sesuai jalur kegagalan.
Server dapat mengembalikan alasan `recipient_unverified` atau `authorization_expired` maupun `gateway_unavailable` dan `gateway_rejected` pada jalur yang sesuai.
Objek pembayaran tidak selalu memiliki seluruh atribut contoh karena kegagalan dapat terjadi sebelum Brick mengembalikan pengenal transaksi.
Server menunggu callback maksimal `10` detik pada jalur yang sesuai lalu memeriksa status Brick dengan referensi transaksi awal.
Keputusan `accepted` hanya menyatakan otorisasi diterima dan bukan bukti pembayaran `completed`.
Pemanggil tidak mengulang `execute_payment` atau POST Brick ketika hasil belum pasti karena pemeriksaan status memakai transaksi awal.

### 4. Memeriksa status pembayaran

Pemanggil memeriksa transaksi awal dengan pesan berikut tanpa menerbitkan atau mengonsumsi mandat.

```json
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"get_payment_status","arguments":{"transaction_id":"<TRANSACTION_ID_DARI_OTORISASI>"}}}
```

Alat menerima pengenal dengan pola `demo-[a-f0-9]{16}` dan menolak format lain sebagai error alat MCP.
Hasil yang dikenali membawa `status` dan `gateway_id` beserta `http_status` serta `reference_id` seperti objek `payment`.
Hasil yang belum dikenali membawa `status: unknown` sehingga pemanggil tidak menyimpulkan keberhasilan pembayaran dari ketiadaan error HTTP.

## Mengambil receipt PDF

`execute_payment` otomatis mengubah setiap halaman PDF resmi menjadi gambar PNG melalui Poppler ketika status pembayaran yang dibaca dari Brick menjadi `completed`.
Image Docker memasang `poppler-utils` serta Pillow untuk merender PDF pada resolusi awal 3200 piksel lalu memotong ruang kosong di luar isi bukti dengan margin 24 piksel.
Gambar akhir mempertahankan seluruh kartu putih termasuk ruang bawah setelah referensi beserta margin abu-abu di semua sisi lalu dibatasi pada sisi terpanjang 1600 piksel sebelum dikirim sebagai ImageContent MCP.
Profil Hermes payments meneruskan penanda gambar `MEDIA:` dari hasil alat pada balasan Telegram dalam percakapan yang sama.
Status `processing` serta `failed` dan `unknown` tidak menghasilkan bukti keberhasilan.
Kegagalan pengunduhan bukti tidak mengubah status transfer yang sudah completed dan tidak memicu pengiriman transfer ulang.


Alat `get_transfer_proof` menerima `transaction_id` dengan pola `demo-[a-f0-9]{16}` melalui session MCP yang terautentikasi.
Server memeriksa status transaksi awal pada Brick dan hanya mengunduh bukti apabila statusnya `completed`.
Server memakai `GET /v2/payments/gs/disbursements/proof/{disbId}/download` dengan pengenal Brick dari pemeriksaan status.
Server memeriksa tanda awal `%PDF-` sebelum menyimpan bukti pada volume `proof-data` yang dipasang di `/proofs`.
Pemanggilan berikutnya membaca file yang tersimpan agar tidak mengulang unduhan yang dibatasi Brick sebanyak lima request per jam.
Alat mengembalikan ImageContent MCP dengan tipe `image/png` untuk setiap halaman hasil render dan bukan resource PDF.
Gateway Hermes menyimpan gambar lalu meneruskan penanda `MEDIA:` sebagai foto Telegram.

```json
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"get_transfer_proof","arguments":{"transaction_id":"<TRANSACTION_ID_DARI_OTORISASI>"}}}
```

Pemeriksaan langsung pada transaksi sandbox yang sudah ada menghasilkan HTTP 200 dengan tipe `application/pdf` serta 15081 byte dan tanda awal PDF yang valid.
Pemeriksaan tidak membuat pembayaran baru dan tidak menganggap dokumen sandbox sebagai bukti perpindahan dana riil.
Sumber endpoint berada pada https://docs.onebrick.io/api/transfer-proof.

## Pengujian: request keluar menuju Brick

Server pembayaran mengirim *request* berikut secara internal dan bukan melalui alat tambahan untuk pemanggil.
Server memperoleh token Brick baru sebelum setiap operasi dengan `GET /v2/payments/auth/token` memakai HTTP Basic authentication dari kredensial Brick.
Server membaca token dari `data.accessToken` lalu mengirim header `publicAccessToken: Bearer <TOKEN_BRICK>` pada operasi berikutnya.

| Operasi | Metode dan URL | Parameter atau *payload* | Data *response* yang dibaca kode |
|---|---|---|---|
| Token Brick | Server mengirim `GET https://sandbox.onebrick.io/v2/payments/auth/token`. | Server memakai Basic authentication tanpa *payload* JSON. | Server membaca string `data.accessToken` yang tidak kosong. |
| Validasi rekening | Server mengirim `GET https://sandbox.onebrick.io/v2/payments/gs/bank-account-validation`. | Server mengirim parameter `accountNumber=<destination>` dan `bankShortCode=<bank_code>`. | Server mencocokkan `data.bankShortCode` serta `data.accountNo` dan membaca `data.accountName`. |
| Pembayaran | Server mengirim `POST https://sandbox.onebrick.io/v2/payments/gs/disbursements`. | Server mengirim objek pembayaran di bawah sebagai JSON. | Server membaca `data.id` serta `data.attributes.referenceId` dan `data.attributes.status` pada HTTP `200`. |
| Status transaksi | Server mengirim `GET https://sandbox.onebrick.io/v2/payments/gs/disbursements/transaction`. | Server mengirim parameter `referenceId=<transaction_id>`. | Server membaca bentuk transaksi yang sama dengan *response* pembayaran. |

Server menyusun *payload* pembayaran Brick dengan bentuk berikut.

```json
{
  "referenceId":"<TRANSACTION_ID_DARI_OTORISASI>",
  "description":"<TRANSACTION_ID_DARI_OTORISASI>",
  "amount":10000,
  "disbursementMethod":{
    "type":"bank_transfer",
    "bankShortCode":"BCA",
    "bankAccountNo":"<REKENING_SANDBOX_VALID>",
    "bankAccountHolderName":"<NAMA_DARI_VALIDASI_BRICK>"
  }
}
```

Server hanya menerima status `processing` atau `completed` maupun `failed` dengan referensi yang cocok sebagai hasil transaksi yang dikenali.
Server tidak mempercayai nama penerima dari *payload* pemanggil karena nama berasal dari validasi rekening Brick.
Pengujian registry tidak membutuhkan *request* keluar tersebut sehingga hasil waktu registry tidak tercampur waktu Brick.

## Pengujian: kontrak callback

Pengirim mengirim `POST` ke URL callback publik dengan `Content-Type: application/json`.
Contoh berikut menunjukkan notifikasi dengan referensi pada lokasi yang pertama dibaca penerima callback.

```json
{
  "data":{
    "attributes":{
      "referenceId":"demo-0123456789abcdef",
      "status":"completed"
    }
  }
}
```

Penerima menyimpan badan asli beserta referensi pada SQLite lalu mengembalikan HTTP `200` dengan *response* berikut.

```json
{"ok":true,"referenceId":"demo-0123456789abcdef"}
```

Penerima juga dapat mengambil referensi dari header `x-brick-test-reference` atau atribut `referenceId` pada level teratas untuk pengujian notifikasi.
Penerima menolak referensi kosong atau bukan string maupun panjang lebih dari `128` karakter dengan HTTP `400` dan `{"ok":false}`.
Penerima menolak JSON rusak dengan HTTP `400` dan menolak badan lebih dari `65536` byte dengan HTTP `413`.
Callback tidak memeriksa Bearer token layanan MCP pada kode penerima sehingga isi notifikasi hanya menjadi bukti penerimaan dan bukan keputusan pembayaran.
Pemanggil tidak memakai `status: completed` dari callback buatan sebagai bukti pembayaran berhasil karena server membaca status melalui Brick yang terautentikasi.
Operator hanya mengirim callback buatan pada pengujian khusus karena *request* yang diterima akan menambah baris pada `receipts`.

## Batas verifikasi dokumentasi

Pemeriksaan dokumentasi telah menjalankan kontrak `/verify` dengan klien HTTP dalam proses dan registry pengganti khusus pengujian tanpa memanggil Brick.
Pemeriksaan tersebut membuktikan bentuk penolakan dan konsumsi pertama beserta pemakaian ulang pada jalur kode tetapi bukan atomisitas Redis atau PostgreSQL pada beban nyata.
Pemeriksaan langsung ke layanan lokal membuktikan bahwa `POST /verify` tanpa token dan `HEAD /mcp` tanpa token mengembalikan HTTP `401`.
Direktori `ztrv/tests` tidak tersedia pada ruang kerja yang diperiksa sehingga README tidak mengklaim pengujian regresi dari direktori tersebut telah berjalan.
Pengujian pembayaran lengkap membutuhkan token layanan yang benar dan rekening sandbox valid beserta persetujuan manusia pada klien MCP.
Pengujian perbandingan registry tetap membutuhkan eksekusi pilot terautentikasi pada kedua pilihan registry dengan mandat baru untuk setiap putaran.
