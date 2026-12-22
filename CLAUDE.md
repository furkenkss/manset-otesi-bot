# Manşet Ötesi Haber Botu (@manset.otesi)

GitHub Actions üzerinde cron ile çalışan Instagram haber otomasyonu. Sunucu yok; her tur bir workflow çalıştırmasıdır.
Kardeş repo: `furkenkss/manset-otesi-spor-bot` (@mansetotesispor). Kodun büyük kısmı iki repoda aynıdır, ayrı bakım gerekir.

## Akış
RSS'ten haber çek → kaynak güvenilirliği + çapraz doğrulama + tekrar kontrolü → Gemini ile özet/görsel denetimi →
Pillow/ffmpeg ile kart, Story, Reels üret → medyayı herkese açık URL'ye koy → Instagram Graph API ile yayınla →
`posted.json` güncelle ve commit'le.

## Dosyalar
| Dosya | Görev |
|---|---|
| `bot.py` | Ana akış (`main()`), haber seçimi, caption, kart/Reels üretimi, Instagram yayını |
| `ai_editor_agent.py` | Gemini Vision yayın ajanı: görsel denetimi (`gemini_vision_review`), büyüme/estetik özellikleri |
| `gemini_client.py` | Gemini REST istemcisi: model yedek zinciri, anahtar `x-goog-api-key` başlığında |
| `graph_config.py` | `GRAPH_BASE` (Graph API sürümü tek yerde) |
| `media_host.py` | Instagram'ın indireceği görsel/video: `media` dalına geçmişsiz tek commit olarak yayınlar |
| `editorial_team.py` | Metin/UI temizliği, editör ajanları, paylaşım uzmanı |
| `board_upgrades.py`, `growth_engine_v2.py`, `growth_and_ops.py`, `ops_plus.py`, `media_hd.py` | Büyüme, operasyon, bildirim, HD görsel modülleri |
| `telegram_sync.py` | Telegram'dan komutla workflow tetikleme / dosya güncelleme köprüsü (yalnızca bu repoda; iki repoyu yönetir) |
| `original_content.py` + `content_bank/` | Telifsiz özgün bilgi carousel'ları: kendi yazdığımız evergreen kartlar (JSON), Pillow ile 6 slayt (kapak, 4 bilgi, takip et kapanışı), Story duyurusu. `mode=original`, günde en çok 2 (sabah/akşam slot kilidi) |
| `cronjob_sync.py` + `cronjob_sync.yml` | cron-job.org köprüsü: workflow'daki her cron slotu için cron-job.org'da `workflow_dispatch` işi kurar (GitHub cron gecikmesine karşı). Elle çalışır: plan/sync/refresh/remove |
| `bot.refine_news_category` | Kategori düzeltme: EKONOMİ akışından gelen haber yalnız içerikte karşılığı varsa (başlıkta ekonomi sözcüğü ya da özette ≥2 farklı) EKONOMİ kalır; personel alımı/KPSS, dava, siyaset GÜNDEM, yabancı ülke DÜNYA olur. Örnekler: `tests/test_kategori.py` |
| `category_desks.py` | Kategori masaları (kural tabanlı, Gemini harcamaz): "O anlar kamerada" gibi video vaadini başlık/özetten siler, taze büyük depremi (TR ≥5.0, dünya ≥6.5) SON DAKİKA olarak işaretler (`desk_major_event`) |
| `quake_map.py` + `geo/turkiye_harita.json` | Telifsiz deprem harita kartı: deprem haberinde (≥4.0, Türkiye ve çevresi) yayıncı fotoğrafı yerine AFAD → Kandilli → USGS açık verisinden merkez üssünü bulup Natural Earth (kamu malı) sınırlarıyla harita çizer; özet başına "Merkez üssü • Derinlik • Saat" ekler. Veri yoksa il merkezine, o da yoksa normal fotoğrafa düşer |
| `account_guard.py` | Hesap koruma (bot/spam incelemesine karşı): API erişim engeli: code 200 + 5258005 "API access blocked" (`api_blocked`, uygulama düzeyi) tur başarısız olmadan çıkar (exit 0), 24 saat soğuma, Telegram bildirimi 24 saatte bir (`api_blocked_notified_at`), engel sonrası doğrulama/kota çağrısı yok; token değişince (`note_token`) soğuma hemen kalkar (2207051'in aksine); yayın günlüğü, akış gönderileri arası en az 10 dk, saatte en çok 3 akış / 6 toplam yayın (gerekirse turu birkaç dk erteler, sığmazsa atlar), 02:30–07:00 TSİ gece sessizliği (Meta soğuması son 8 saatte bittiyse 23:00–07:00 arası da paylaşım yok, hesap sabah döner), Meta `content_publishing_limit` kotasının %85'inde durma, hesap engeli (368 / 2207042 / tek başına 2207051) sonrası 3 → 12 → 24 saat soğuma; code 4 + 2207051 "Application request limit reached" Instagram hesap yayın kısıtıdır (spam koruması; hesaba bağlı, yeni token/uygulama kaldırmaz): 1 → 3 → 6 saat; saf uygulama limitleri 17/32/613: 1 saat. Akış duraklatması: code 4 + 2207051 yalnız akış yayınında (`post_publish`/`carousel_publish`) gelir ve gönderi doğrulamayla yayında bulunursa hesap soğumaya alınmaz; yalnız Post/Carousel/özgün carousel `feed_pause_until` kadar (3 saat, 24 saatte ikinci olursa 6) atlanır, Story ve Reels sürer (`feed_pauses` 14 gün, Telegram: "Akış gönderileri X saat duraklatıldı"). Doğrulanamayan ya da Story/Reels adımındaki 2207051 eski tam soğumayı korur; atlanan özel paylaşımlar 'yapıldı' sayılmaz. Turlar arası (Story dahil) son yayından en az 8 dk (tur başında; tur içi Post+Story eşi muaf) Durum `posted.json` > `account_guard`. Elle çalıştırma tempo ve gece kuralından muaf ama Meta soğumasına uyar (engel sürerken deneme engeli uzatıyor); deneme modu tamamen muaf |
| `video_reels.py` + `data_reels.py` + `assets/` + `music/` | Telifsiz gerçek video Reels: Pexels/Pixabay/Coverr stok klipleri (hassas haberde fotoğrafa döner; görsele kaynak/temsili notu yazılmaz, açıklamada yalnız şart olan atıf: Coverr, Unsplash, Wikimedia CC BY, CC BY müzik), uzay/bilimde NASA ve Wikimedia (yalnız CC0/PD/CC BY), hızlı geçişli liste videosu, veri animasyonları (haber: AFAD/USGS deprem haritası, Frankfurter dolar/euro grafiği; spor: maç akışı, puan durumu). Müzik: `music/manifest.json` > Freesound CC0 > sentez. Lisanslar `posted.json` > `media_licenses`, kullanılan klipler `video_clips_used`, özel video durumları `video_specials`. Dolar/euro grafiği 30 günde bir çıkar (`FX_CHART_MIN_DAYS`, son yayın `fx_chart_last`; kullanıcı isteği 22.12.2026), arada o slot normal haber Reels'i olur. TV/kulüp/yayıncı videosu ve seslendirme yok |
| `account_guard.py` (ek) | Meta API ölçümü: `install_api_counter` Graph çağrılarını sayar, tur sonunda log + `posted.json > meta_api_calls[gün] = {publish, other, limit}` (14 gün); `nonessential_api_allowed()` soğuma/limit/yüksek kotada yayın dışı çağrıları (yorum temizliği, canlı doğrulama, token, son açıklamalar) atlatır. 2207052/9004 yedek URL denemesi turda en çok 1 ve yalnız yedek URL erişilebilirse. `note_token`: token değişince (ör. yeni Meta uygulaması; parmak izi `account_guard.token_fp`) yalnız saf uygulama istek limiti (17/32/613) soğumasını kaldırır; code 4 + 2207051 soğuması ve hesap engeli kalkmaz |
| `account_guard.py` (spam önleme) | code 4 + 2207051 kısıtına karşı (günlük tempo kısılmadı): otomatik ilk/düzeltme yorumu varsayılan KAPALI (`ENABLE_FIRST_COMMENT=1` açar); spam yorum gizleme en çok 6 saatte bir ve yayından ≥30 dk sonra; tur içi iki yayın arası 75–150 sn (`SAME_RUN_GAP_SEC`); soğuma sonrası 3 saat ısınma (turda 1 yayın, Story eşi atlanır, yayınlar arası ≥25 dk, ilk tur bitişten ≥15 dk sonra); açıklamada ≤5 hashtag (kategori havuzundan dönüşümlü), CTA/takip satırı üst üste tekrar etmez (`pick_rotating`, `account_guard.recent_variants`), 24 saatte aynı ilk satır tekrarında saat eklenir (`finalize_caption`); son dakika yayınından önce 20–90 sn gecikme. Workflow timeout 30 dk |
| `account_guard.py` (erişim kesintisi) | code 100 + subcode 33 "Object with ID ... does not exist": nesne IG hesabıysa token hesaba erişemiyor demektir (Instagram kısıtlaması/doğrulaması, Facebook sayfası bağı ya da izin; kod hatası değil). code 190 (geçersiz token) aynı işlenir. 22.12.2026'da nedeni Instagram'ın haber hesabından kimlik doğrulaması istemesiydi. Tur exit 0 ile atlanır, `account_guard.access_lost.active` yazılır, Telegram kesinti başına bir kez. Sonraki turlar paylaşım denemez, en sık saatte bir (elle çalıştırmada ve token değişince hemen) tek GET ile yoklar, erişim dönünce kendiliğinden sürer; soğuma/ısınma başlatmaz. Medya konteyneri için gelen 100/33 yalnız o turu atlatır |
| `dry_run.py` | `DRY_RUN=1` deneme modu: Instagram/ImgBB/Telegram/Discord sahte, çıktılar `dryrun_out/` → `media` dalı |
| `insights_weekly.py` | Pazartesi ilk turda haftalık etkileşim raporu (en çok 3 Graph çağrısı: takipçi + son 50 medya reach/saved/shares) → `posted.json` > `insights_weekly[YYYY-Www]` (12 hafta) + Telegram; gece yarısı sonrası ilk turda Telegram'a Instagram yayın kanalı için hazır günün özeti metni (`channel_summary_sent`). Soğumada ve DRY_RUN'da çalışmaz |
| `weekly_quiz.py` | Pazar akşamı özgün carousel slotunda (`original_pm`) "Haftanın 5 Haberi/Spor Testi": son 7 günün haberlerinden (`posted.json` > `weekly_pool`) 4–5 çoktan seçmeli soru (kural tabanlı + Gemini, metne dayanmayan soru atılır), cevap anahtarı slaytı. Kilit `weekly_quiz[hafta]`; üretilemezse normal özgün kart |
| `selection_balance.py` | Haber seçimi dengesi (yalnız sıralama): günde en az 2 TEKNOLOJİ (12:00'den sonra 0, 18:00'den sonra <2 ise uygun teknoloji öne alınır; indirim/kampanya/inceleme/spor elenir), aynı gün aynı kaynaktan en çok 3 ve aynı yayın çizgisi grubundan en çok 5 haber (uygun haber kalmazsa gevşer; son dakika/`desk_major_event` muaf). Sayaç `posted.json` > `source_mix[gün]` (3 gün) |
| `local_focus.py` | Yerel haber önceliği (kullanıcı isteği 21.12.2026, kural tabanlı): haber kategoriden bağımsız başlık/özetten yerel/dış/nötr ayrılır (Türkiye'yi ilgilendiren dış haber yerel). Puanda yerel +20, dış −45 (DÜNYA kategori bonusu 0). Seçimde yerel/nötr aday varken dış haber seçilmez; hiç kalmazsa yayın kaçmasın diye dış habere düşer. Dış haber yalnız "çok büyük" olaysa son dakika olur; afet masası muaf |
| `odd_news.py` | İlginç haber masası (kullanıcı isteği 21.12.2026, kural tabanlı): rekor/keşif/bilim/hayvan/alışılmadık olay haberini GÜNDEM/DÜNYA'dan `İLGİNÇ` kategorisine taşır; yaşam/bilim akışları (`odd_only`) yalnız ilginç haber verir. Ölüm/şiddet/kaza, bilgi saklayan tık tuzağı, burç/fal, sağlık mucizesi, magazin, reklam elenir; soru başlık ilginç sayılmaz. Günde en çok 2, 13:00'ten sonra hâlâ 0 ise öne alınır (teknoloji kotası önce). Yerel öncelik cezası/elemesi ve 2. kademe tek kaynak kuralı İLGİNÇ'e uygulanmaz. Tempo değişmez, yalnız sıralama |
| `econ_calendar.py` + `assets/ekonomi_takvimi_*.json` | Pazartesi 11–15 TSİ Post turunda "BU HAFTA EKONOMİDE NE VAR?" carousel'ı (TCMB PPK, Fed FOMC; elle doğrulanmış resmi tarihler, uydurma yok). O hafta <2 olay varsa yapılmaz. Kilit `econ_calendar[YYYY-Www]` yayından önce yazılır; Post sayacı normal artar. TÜİK tarihleri yayımlanınca JSON'a `tuik_tufe` olarak eklenebilir |
| `site_artigi.py` | Haber metninin başındaki menü/etiket/başlık/"Editör:" bloğunu ve sondaki "Devamı için tıklayınız" gibi artıkları siler (`enrich_summary_from_url` çıkışında). İki repoda aynı dosya; yeni site kalıbını `tests/test_site_artigi.py`'ye örnekle ekle |
| `aciklama_denetcisi.py` | Açıklama denetçisi (22.12.2026; iki repoda aynı dosya): sayfaya gömülü tweet/Instagram bloğu, sosyal medya bağlantısı ve İngilizce cümleyi haber metninden siler; haberde karşılığı olmayan kişi/lig/konu etiketini ayıklar (`supported_tags`, `topic_in`). `editorial_review_before_publish` sonunda `gemini_audit`: Post ve **Reels** açıklamasını Gemini okur (kart basılmadan önce, 1 istek). Gemini metni yeniden yazamaz, yalnız birebir geçen artığı/etiketi/uymayan soruyu sildirir; okunamazsa yayın durmaz. Yeni kalıbı `tests/test_aciklama_denetcisi.py`'ye ekle |
| `son_denetim.py` | **Son denetim kapısı (22.12.2026, kullanıcı isteği; iki repoda aynı dosya):** her paylaşım (Post, carousel'in bütün sayfaları, Story, Reels'ten 4 kare + açıklama) yayından hemen önce `bot._final_gate` → `son_denetim.gate`'ten geçer: kurallar (artık, bozuk karakter, boş görsel, siyah video) + Gemini okuması. Düzeltilebilen açıklama düzeltilir; kalan hata ikinci okumada doğrulanırsa paylaşım engellenir (Telegram). Engel sonrası: haberde hatalı cümle çıkarılıp aynı haber, olmazsa sıradaki haber (en çok 3 deneme, 5 dk); özel kartta `run_special` 'yapıldı' işaretini geri alır, sonraki turda bir kez daha denenir, bu tur haberle sürer; özgün carousel sıradaki kartla denenir. Gemini'ye iki denemede ulaşılamazsa yalnız kurallarla yayınlanır. Kilit: `_post_media_publish` denetim izni (`consume_pass`) yoksa yayını reddeder. Yayınlanmış gönderi silinip yeniden yüklenmez. Özet: günlük rapor, `posted.json` > `son_denetim` |
| `asgari_ucret.py` | Asgari ücret özel Reels'i (22.12.2026), yalnız elle: `mode=asgari_ucret`, `asgari_net` boşsa toplantı, doluysa (resmi NET, ör. `33.500,50`) SON DAKİKA sonuç Reels'i; brüt ve zam oranı netten hesaplanır. Açlık/yoksulluk sınırı TÜRK-İŞ'ten: `LIMIT_MONTH`, `HUNGER`, `POVERTY` yeni ay açıklanınca birlikte güncellenir. Tekrar kilidi `posted.json` > `asgari_ucret` |
| `gunluk_seri.py` | Günlük Reels serisi (iki repoda aynı dosya, 22.12.2026): haberde akşam 19–22 "CEBİNE DOKUNAN 3 GELİŞME", sporda gece 22–02 "GECENİN 3 OLAYI". Bir Reels turunun YERİNE geçer (tempo değişmez), numaralı bölüm, seriye özel takip kapanışı (`follow_outro.set_next_reason`). Yalnız kendi çizimimiz: foto/logo yok. Maddeler paylaşılanlar + RSS'ten kural tabanlı puanla, metin Gemini ile; kaynakta olmayan sayı/isim/iddia ("bir ilk", "rekor") ve rakamı saklayan başlık reddedilir. Haberde tek madde eksikse günlük döviz kuru, sporda biten büyük maç ESPN'den. 3 madde yoksa tur normal habere kalır (günde en çok 2 deneme). Yorum/etiket/beğeni çağrısı ve saat sözü yazma (Meta etkileşim yemi, `BAIT_RE`). Durum `posted.json` > `gunluk_seri`; yeni haberler `today_items`'a `seri: true` ile girer. Deneme: `mode=seri` + `dry_run` |
| `posted.json` | Paylaşılanlar, günlük sayaçlar, token kontrol tarihi. **Botlar `main`'e yazar.** |
| `.telegram_sync_state.json` | Telegram köprüsünün son işlenen update id'si. Botlar `main`'e yazar. |

## Workflow'lar (`.github/workflows/`)
- `instagram_news_bot.yml`: 12 Reels, 7 Post/özgün kart, 12 Story, 2 saatte bir son dakika taraması (en çok 4/gün). Saatler TSİ = UTC+3.
  Bot kendi içinde 2–9 dk rastgele bekler (`SKIP_JITTER` ile atlanır); `timeout-minutes: 20`.
  Elle ve zamanlanmış çalıştırmalar tek `concurrency` grubunda sıralanır (`cancel-in-progress: false`; GitHub grupta yalnızca 1 bekleyen çalıştırma tutar). Paralel çalışma aynı haberi iki kez paylaştırıyordu.
- `telegram_sync.yml`: 15 dakikada bir. Yalnızca özel sohbetten ve `TELEGRAM_CHAT_ID` hesabından komut kabul eder.
- Kurulum `.github/scripts/kurulum.sh` (iki repoda aynı): paket indirme 90 sn'de bitmezse kesilir, ana Ubuntu sunucusuyla 2 kez daha denenir. Bottan önce çalışır, paylaşımı tekrarlatmaz. Yeni paket oraya eklenir.
- Her ikisinde de `posted.json` commit adımı `if: always()` ve çakışmada uzak sürümle birleştirip yeniden dener. Bu, yayın sonrası hata olsa bile tekrar paylaşımı önler; bozma.

## Deneme modu (DRY_RUN) ve zamanlama
- Actions > workflow > Run workflow > `dry_run` kutusu: bot gerçek RSS/ESPN/Gemini ile her şeyi üretir ama hiçbir şey yayınlamaz,
  `posted.json` commit edilmez; görseller ve açıklamalar (`log.jsonl`) `media` dalına `dryrun-*` adıyla konur (2 saat kalır).
  Her değişiklikten sonra önce deneme modunda çalıştırıp çıktıları gözle kontrol et.
- Yayın fonksiyonları (`publish_feed_post`, `publish_story`, `publish_reel`, carousel) yayınlarsa doğru (truthy), kurul reddederse False döner.
  Durum ("paylaşıldı") yalnızca yayın başarılıysa işaretlenmeli.
  Carousel da kuruldan geçer (ilk slayt + açıklama). Reddedilen haberin linki işaretlenir (her turda takılmasın) ama sayaç artmaz.
- Özel paylaşımlar tam saat yerine zaman penceresinde çalışır (GitHub cron'u saatlerce gecikebiliyor). Spor botunda "yayın günü"
  04:00 TSİ'de başlar (`special_days` anahtarı); günlük sayaçlar (`daily_counts`) takvim gününe göredir.
- Her sabah 07:00 sonrası ilk tur dünün raporunu Telegram'a yollar (`maybe_send_daily_report`).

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
Opsiyonel repo değişkenleri (Settings > Secrets and variables > Actions > Variables; boşsa kod varsayılanı):
- `GEMINI_MODEL`: virgüllü model listesi, başa eklenir (varsayılan zincir `gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-3.8-flash`; `gemini-2.5-flash` Aralık 2026 itibarıyla 404 veriyor)
- `GRAPH_API_VERSION`: varsayılan `v25.0` (v21.0 21 Ocak 2027'de kapanıyor)
- `MEDIA_BLOCKLIST_SOURCES`: virgüllü kaynak adları; bu yayıncıların fotoğraf/videosu kullanılmaz (itiraz gelirse)
- `SHOW_SOURCE_CREDIT`: `1` ise kart/açıklamalarda `Kaynak:` satırı geri gelir (varsayılan kapalı, kullanıcı isteği)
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

## Bilinen açık konular
- `normalize_tr_sports_name`, `sort_and_validate_schedule_rows` bu botta tanımlı değil; `globals()` koruması arkasında ölü kod (spor botunda tanımlı).
- `editorial_team.py` / `media_hd.py` içinde bot.py'de yeniden tanımlandığı için kullanılmayan kopyalar var (`strip_ui_junk` vb.). Çalışan sürüm `bot.py`'dekidir.
- Instagram token'ı elle yenileniyor (otomatik yenileme yok); `main()` günde bir kez kalan süreyi kontrol edip ≤7 günde bildirim gönderir.
- Haber fotoğrafları yayıncı sitelerinden çekilir; lisans yok ve `Kaynak:` satırı artık varsayılan kapalı. Risk için `MEDIA_BLOCKLIST_SOURCES`.
- Repo public olmak zorunda: Instagram, `raw.githubusercontent.com` URL'lerinden medya indirir.
