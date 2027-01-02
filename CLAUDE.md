# Manşet Ötesi Haber Botu (@manset.otesi)

GitHub Actions üzerinde cron ile çalışan Instagram haber otomasyonu. Sunucu yok; her tur bir workflow çalıştırmasıdır.
Kardeş repo: `furkenkss/manset-otesi-spor-bot` (@mansetotesispor). Kodun büyük kısmı iki repoda aynıdır, ayrı bakım gerekir.

## Akış
RSS'ten haber çek → kaynak güvenilirliği + çapraz doğrulama + tekrar kontrolü → Gemini ile özet/görsel denetimi →
Pillow/ffmpeg ile kart, Story, Reels üret → medyayı herkese açık URL'ye koy → Instagram Graph API ile yayınla →
`posted.json` güncelle ve commit'le.

## Kalıcı kararlar (kullanıcının)
- Yeni içerik: ayrıntı bütün platformlarda aynı, tek platforma düzeltme yapma. Haber içeriği net ve sade olur; slogan yok.
- **Kapalı, kullanıcı istemeden açma:** `silinen_esitle.py` (`SILINEN_SIL`), `deneme_reels.py` (`TRIAL_REELS`).
- Videoda **kancaya aşırı önem**: her haber videosu dev puntolu kutularla açılır (`dikey_kart.intro`). X'e kapak basılmaz.
- Yayıncının "SON DAKİKA" görseli, bulanık ya da habere uymayan klip ve fotoğraf kullanılmaz; "fotoğraftan video" (parallax) beğenilmedi.
- Kim/ne olduğu başlıktan anlaşılmayan, eski ya da haber olmayan içerik paylaşılmaz.
- Tema: Sevgililer Günü ve kandil yok.
- Aynı olay iki kez paylaşılmaz; paylaşım tekrarı kullanıcının en önemli şikâyetidir.
- Haber hesabı spor paylaşmaz. 4,0 altı deprem hiçbir yerde paylaşılmaz.
- Yerel haber önceliklidir; İran-ABD/İsrail savaşı istisna, günde en çok 4 öne alınır (furkan 2.01.2027).
- Piyasalar kartı kaldırıldı (1.01.2027, PR 174: ilgi düşüktü), geri ekleme.

## Dosyalar
**Bir dosyaya dokunmadan ya da yeni özellik önermeden önce ayrıntısını oku:** `grep -F '<dosya>' DOSYALAR.md` (kural, geçmiş hata, eşik ve test adı orada).
Dosya adına bağlı olmayan dersler (deprem eşiği, son dakika, izlenme ölçümü...) da orada: `grep '^| [^`]' DOSYALAR.md`
Yeni dosya ya da kural: ayrıntı `DOSYALAR.md`'ye, buraya yalnız tek kısa satır. Bu dosya 200 satırı geçmesin.

- `bot.py`: Ana akış, haber seçimi, caption, kart/Reels üretimi, Instagram yayını
- `ai_editor_agent.py`: Gemini Vision yayın ajanı
- `gemini_client.py`: Gemini istemcisi, model yedekleri, kota
- `graph_config.py`: Meta API adresi ve sürümü
- `media_host.py`: Görsel/videoyu Instagram'ın indireceği adrese koyar
- `editorial_team.py`: Metin/UI temizliği, editör ajanları, paylaşım uzmanı
- `board_upgrades.py`, `growth_engine_v2.py`, `growth_and_ops.py`, `ops_plus.py`, `media_hd.py`: Büyüme, operasyon, bildirim, HD görsel modülleri
- `telegram_sync.py`: Telegram'dan komutla workflow tetikleme / dosya güncelleme köprüsü
- `original_content.py` + `content_bank/`: Telifsiz özgün bilgi carousel'ları
- `cronjob_sync.py` + `cronjob_sync.yml`: cron-job.org köprüsü (zamanlama)
- `bot.refine_news_category`: Kategori düzeltme
- `category_desks.py`: Kategori masaları, video vaadi, deprem eşiği
- `quake_map.py` + `geo/turkiye_harita.json`: Deprem haritası kartı
- `account_guard.py`: Hesap koruma, Meta API sayacı ve kotası, akış duraklatma
- `video_reels.py` + `data_reels.py` + `assets/` + `music/`: Telifsiz video Reels; data_reels: veri Reels'leri
- `facebook_reels.py`: Reels'i Facebook sayfasına da yükler
- `acil.py` + `acil_tarama.py`: Acil şerit: son dakika bekleyen turu beklemez
- `tema.py`: Özel gün temaları
- `dry_run.py`: DRY_RUN=1 deneme modu
- `insights_weekly.py`: Haftalık etkileşim raporu
- `weekly_quiz.py`: Pazar testi carousel'ı
- `selection_balance.py`: Kategori/kaynak dengesi, spor engeli
- `local_focus.py`: Yerel haber önceliği, savaş gündemi (is_hot) payı
- `odd_news.py`: İlginç haber masası
- `econ_calendar.py` + `assets/ekonomi_takvimi_*.json`: Pazartesi ekonomi takvimi carousel'ı
- `isimsiz.py`: Kim/ne belli olmayan başlığı eler, kısa kancayı yazar
- `ozet_satiri.py`: Özet listelerinde asıl bilgi cümlesi
- `site_artigi.py`: Sayfadan çekilen metindeki menü/etiket artığını siler
- `aciklama_denetcisi.py`: Açıklama metni denetçisi
- `son_denetim.py`: Her paylaşımdan önceki son denetim kapısı
- `asgari_ucret.py`: Asgari ücret özel Reels'i (yalnız elle)
- `econ_flash.py` + `econ_flash_scan.yml`: Ekonomi son dakika hızlı yolu
- `gunluk_seri.py`: Günlük Reels serisi
- `post_reels.py`: Tek görselli gönderiyi Reels'e çevirir
- `gorsel_secimi.py`: Haber fotoğrafı ve stok klip denetimi
- `konum_karti.py`: Fotoğraf yoksa kendi çizimimiz: il haritası, konu simgesi, savaş haritası
- `serbest_foto.py`: Serbest lisanslı kişi/kurum fotoğrafı
- `yol_haritasi.py` + `geo/yollar.json` + `araclar/yol_verisi.py`: Ulaşım projesi güzergâh animasyonu
- `kalite.py` + `foto_buyut.py`: En az Full HD görsel/video
- `carousel_link.py`: Carousel yayınlanınca gönderi linki Telegram'a gider
- `bas_denetci.py` + `bas_denetci.yml`: Yayınlanan gönderiyi sonradan okuyan baş denetçi
- `silinen_esitle.py`: KAPALI: silinen gönderinin kopyalarını siler
- `araclar/gonderi_dokum.py` + `gonderi_dokum.yml`: Günlük denetim dökümü (yalnız okur)
- `yeni_yil.py` + `yarin.py` + `sahne_reels.py` + `assets/yeni_yil_2027.json`, `assets/yarin_takvimi.json`: 1 Ocak'ta neler değişiyor, her akşam Yarın ne var
- `kapak.py`: Reels kapağı
- `deneme_reels.py`: KAPALI: deneme Reels'i
- `dikey_kart.py`: Haberin 9:16 kartı ve kanca (intro)
- `x_paylasim.py`: X paylaşımı (Buffer)
- `x_analiz.py`: X günlük analizi
- `.claude/agents/`: Ajan ekibi (botlar kullanmaz)
- `.claude/rules/sade-kod.md`: Sade kod kuralı
- `hf_kart.py` + `assets/mac_sonu_hf/kart.html`: Haber kartı videosu (HyperFrames)
- `zam_hesabi.py` + `son_basvuru.py`: Sana ne kadar: zam hesabı; son başvuru hatırlatması
- `posted.json`: Paylaşılanlar, günlük sayaçlar, token kontrol tarihi
- `.telegram_sync_state.json`: Telegram köprüsünün son işlenen update id'si
- `ayni_olay.py`: Aynı olay iki kez paylaşılmaz

## Workflow'lar (`.github/workflows/`)
- `instagram_news_bot.yml`: 12 Reels, 7 Post/özgün kart, 12 Story, 2 saatte bir son dakika taraması (en çok 4/gün). Saatler TSİ = UTC+3.
  Bot kendi içinde 2–9 dk rastgele bekler (`SKIP_JITTER` ile atlanır); `timeout-minutes: 45`.
  Zamanlanmış turlar tek `concurrency` grubunda sıralanır (`queue: max`: bekleyen iptal edilmez). Elle/tarayıcıyla başlatılan tur ayrı acil şerittedir (`acil.py`).
- `econ_flash_scan.yml`: 5 dakikada bir ekonomi son dakika taraması (yukarıda); paylaşımı ana bot yapar, kendi concurrency grubu var.
- `telegram_sync.yml`: 15 dakikada bir. Yalnızca özel sohbetten ve `TELEGRAM_CHAT_ID` hesabından komut kabul eder.
- Kurulum `.github/scripts/kurulum.sh` (iki repoda aynı): paket indirme 90 sn'de bitmezse kesilir, ana Ubuntu sunucusuyla 2 kez daha denenir. Bottan önce çalışır, paylaşımı tekrarlatmaz. Yeni paket oraya eklenir.
- Her ikisinde de `posted.json` commit adımı `if: always()` ve çakışmada uzak sürümle birleştirip yeniden dener. Bu, yayın sonrası hata olsa bile tekrar paylaşımı önler; bozma.

## Telegram'a kendiliğinden bildirim yok (furkan 24.12.2026)
furkan Telegram'a bakmıyor, bildirimleri kapalı. Yukarıda "Telegram" diye geçen kendiliğinden bildirimlerin hepsi artık `kayit.yaz()` ile repodaki `bildirim_kaydi.jsonl`'a düşer (`send_ops_notification` dahil; iş akışının son adımı `.github/scripts/kayit_gonder.sh` main'e ekler, son 500 satır). Sabah denetimi bu dosyayı okur; kullanıcıdan bir şey gerekiyorsa proje sohbetinde söylenir. Carousel linki gönderilmez. Telegram'a yalnız istenen şey gider: komut köprüsü, elle çalıştırılan gönderimler, Buffer yayını olmazsa TikTok yedek videosu (spor). Yeni bildirim eklerken Telegram'a istek atma. Test: `tests/test_kayit.py`

## Deneme modu (DRY_RUN) ve zamanlama
- Actions > workflow > Run workflow > `dry_run` kutusu: bot gerçek RSS/ESPN/Gemini ile her şeyi üretir ama hiçbir şey yayınlamaz,
  `posted.json` commit edilmez; görseller ve açıklamalar (`log.jsonl`) `media` dalına `dryrun-*` adıyla konur (2 saat kalır).
  `media` dalı herkese açıktır ve eski commit'ler silinse de GitHub'da okunabilir: başka sitenin ham sayfasını ya da sır içerebilecek çıktıyı oraya koyma.
  `dry_run.publish_outputs` metin dosyalarındaki anahtar/token biçimlerini maskeler; bu yolu atlayıp `publish_media` ile metin yükleme. Test: `tests/test_deneme_sir.py`
  Her değişiklikten sonra önce deneme modunda çalıştırıp çıktıları gözle kontrol et.
- Yayın fonksiyonları (`publish_feed_post`, `publish_story`, `publish_reel`, carousel) yayınlarsa doğru (truthy), kurul reddederse False döner.
  Durum ("paylaşıldı") yalnızca yayın başarılıysa işaretlenmeli.
  Carousel da kuruldan geçer (ilk slayt + açıklama). Reddedilen haberin linki işaretlenir (her turda takılmasın) ama sayaç artmaz.
- Özel paylaşımlar tam saat yerine zaman penceresinde çalışır (GitHub cron'u saatlerce gecikebiliyor). Spor botunda "yayın günü"
  04:00 TSİ'de başlar (`special_days` anahtarı); günlük sayaçlar (`daily_counts`) takvim gününe göredir.
- Her sabah 07:00 sonrası ilk tur dünün raporunu Telegram'a yollar (`maybe_send_daily_report`).

## Dikey (9:16) video ve Story'de sayfa adı yazılmaz (furkan 27.12.2026)
Reels, Story, Shorts, TikTok ve Facebook'ta uygulama kendi menüsünü ve profil adını videonun üstüne bindiriyor; gömülü
@hesap adı bunlarla üst üste biniyordu. Yeni dikey şablonda üst 250 px ve alt 360 px'e marka/hesap yazısı koyma; üstteki
"MÖ" rozeti ve ekran ortasındaki takip kapanışı kalır. 4:5 gönderi kartlarındaki imza aynen kalır.

## Yeni paylaşım türü eklerken: son denetim
- Instagram: yalnız `publish_feed_post` / `publish_carousel_post` / `publish_story` / `publish_reel` kullan, denetim kendiliğinden çalışır. Görseli `upload_to_imgbb` ile yükle (denetlenecek yerel dosyayı o kaydeder), Reels'i `OUTPUT_REEL`'e yaz. `media_publish`'i doğrudan çağırma: kilit `RuntimeError` verir.
- `main()` içinde yeni özel kartı `son_denetim.run_special(fonksiyon, ...)` ile çağır (fonksiyon paylaştıysa True döner): engellenen kart 'yapıldı' sayılmaz.
- Instagram dışı gönderim (Facebook, TikTok, Shorts): Instagram'da onaylanmış aynı video/görsel yeniden denetlenmez. Yalnız o platforma giden içerikte göndermeden önce `son_denetim.gate("reel", None, açıklama, handle, video=yol)` çağır (görsel için `gate("post", [yol], açıklama, handle)`); `None` dönerse gönderme, dönen açıklamayı kullan. Bu yolda ardından `son_denetim.consume_pass()` çağır ki izin başka yayına kalmasın.
- Yeni türün meşru tasarımı hata sanılıyorsa `_PROMPT` içindeki "HATA SAYILMAYANLAR" listesine ekle ve iki repoya kopyala. Test: `tests/test_son_denetim.py`, sonra `dry_run`.

## Özgün içerik ve zamanlama (cron-job.org)
- Özgün carousel'lar dış fotoğraf/metin kullanmaz; içerik `content_bank/*.json` içindedir. Yeni kart eklerken sayı/isim/tarih gibi eskiyen bilgi yazma; `validate_item` bozuk Türkçe ve site artığı içeren kartı atlar, kutuya sığmayan metni kesmez, kartı atlar.
- Durum `posted.json` içinde: `original_content.used` (kullanılan kart id'leri, banka bitince baştan döner, son 10 hariç), `special_days[gün]` içinde `original_am`/`original_pm`, `daily_counts[gün].originals`.
- `RUN_SLOT`: zamanlanmış turda cron'un UTC `HHMM` değeri (2 saatlik tarama için `auto`). cron-job.org aynı slotu `workflow_dispatch` `slot` girdisiyle gönderir. `claim_run_slot` slotu 12 saat kilitler: hangisi önce gelirse o çalışır, GitHub'ın geciken kopyası atlanır. Elle çalıştırmada (slot boş) kilit yoktur.
- Secret'lar: `CRONJOB_API_KEY`, `CRONJOB_GH_TOKEN` (yalnızca Actions yazma izni olan ayrı fine-grained token; cron-job.org istek başlığında saklar). Ücretsiz kota günde 100 API isteği; senkron kaldığı yerden devam eder.

## Secret'lar ve değişkenler
Secret: `IG_USER_ID`, `IG_ACCESS_TOKEN`, `GEMINI_API_KEY`, `IMGBB_API_KEY`, `PIXABAY_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `DISCORD_WEBHOOK_URL`, opsiyonel `PEXELS_API_KEY`, `FREESOUND_API_KEY`, `COVERR_API_KEY` (Demo: saatte 50 istek, açıklamada "Videos by Coverr") ve `UNSPLASH_ACCESS_KEY` (makale fotoğrafı yoksa/bozuksa yedek foto; fotoğrafçı atfı + download_location ping) (ücretsiz), `GH_SYNC_PAT`.
Opsiyonel secret `FB_PAGE_TOKEN` (Facebook sayfa token'ı; `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`; Meta uygulaması Live modda olmalı, yoksa gönderiyi yalnız uygulama rolü olanlar görür). Kontrol: `facebook_kontrol.yml` (elle, yalnız okur). `mode=izlenme` (`araclar/facebook_izlenme.py`) sayfadaki videoların izlenmesini kayda yazar (yalnız okur, hep başarılı biter). 27.12.2026 ölçümü: 11:00 TSİ'den sonraki ilk 5-6 video ~200+ izlenme alıyor, sonrakiler 0-10 (neden Meta'da belgelenmiş değil).
Opsiyonel repo değişkenleri (Settings > Secrets and variables > Actions > Variables; boşsa kod varsayılanı):
- `GEMINI_MODEL`: virgüllü model listesi, başa eklenir (varsayılan zincir `gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-3.8-flash`; `gemini-2.5-flash` Aralık 2026 itibarıyla 404 veriyor)
- `GRAPH_API_VERSION`: varsayılan `v25.0` (v21.0 21 Ocak 2027'de kapanıyor)
- `MEDIA_BLOCKLIST_SOURCES`: virgüllü kaynak adları; bu yayıncıların fotoğraf/videosu kullanılmaz (itiraz gelirse)
- `SHOW_SOURCE_CREDIT`: kart/açıklamalarda küçük `Kaynak:` satırı (varsayılan AÇIK, furkan 27.12.2026); `0` kapatır
- `ALLOW_PUBLISHER_VIDEO`: `1` ise haber sayfasındaki yayıncı .mp4'ü Reels'te kullanılır (varsayılan kapalı: TRT vb. videolar telifli)
Secret değerlerini sohbete/loga yazma.

## Çalışma kuralları (Claude için)
- **`main`'e doğrudan yazma.** Dal + PR aç. Botlar canlı çalışır; hatalı commit gerçek bir paylaşıma dönüşebilir.
- `main` sürekli ilerler (bot `posted.json` commit'ler). PR açmadan önce `origin/main`'i çek, çakışma varsa çöz.
- `git add -A` yapma; önce `git status` bak. Test sırasında `__pycache__` üretilir, `.gitignore`'da ama yine de kontrol et.
- Bota `git pull/push` ekleme. Medya `media_host.publish_media` ile `media` dalına gider, `main`'e binary commit'lenmez.
- Gerçek Instagram/Gemini anahtarı yok. Test: sahte `requests` ile, geçici bare git repo ile (media_host), `importlib` ile `bot.py` import'u.
  Böyle test edemediğin şeyi PR açıklamasında açıkça yaz.
- Bu repo ve kardeşi aynı kodu paylaşır: bir düzeltmeyi iki repoya da uygula (spor botunda satır numaraları farklı).
- Kullanıcı şimdilik **ücretsiz** ilerliyor (Gemini ücretsiz katman, ImgBB, public repo ile Actions). Ücretli servis ekleme, önce sor.
- Dil: kullanıcıyla Türkçe konuş; kod yorumları ve commit mesajları Türkçe.

## Fotoğraf gürültü filtresi
`media_hd.detect_image_corruption_or_glitch`: yalnız doygunluk yüksekliği ret sebebi değildir (kırmızı bayrak/koltuk dolu gerçek fotoğraf reddedilmişti, 23.12.2026); ayrıca renk sıçraması ya da sert kenar gerekir. İki repoda aynı.

## Bilinen açık konular
- `normalize_tr_sports_name`, `sort_and_validate_schedule_rows` bu botta tanımlı değil; `globals()` koruması arkasında ölü kod (spor botunda tanımlı).
- `editorial_team.py` / `media_hd.py` içinde bot.py'de yeniden tanımlandığı için kullanılmayan kopyalar var (`strip_ui_junk` vb.). Çalışan sürüm `bot.py`'dekidir.
- Instagram token'ı elle yenileniyor (otomatik yenileme yok); `main()` günde bir kez kalan süreyi kontrol edip ≤7 günde bildirim gönderir.
- Haber fotoğrafları yayıncı sitelerinden çekilir; lisans yok (`Kaynak:` satırı izin yerine geçmez). Risk için `MEDIA_BLOCKLIST_SOURCES`.
- Repo public olmak zorunda: Instagram, `raw.githubusercontent.com` URL'lerinden medya indirir.
