# OneSI — çıxış və demo ssenarisi

## Çıxışdan 10 dəqiqə əvvəl

1. Serverləri işə sal (iki ayrı terminal):
   ```
   cd C:\Users\User\OneSI
   set MAIL_ENABLED=false
   python -m uvicorn backend.main:app --port 8000
   ```
   ```
   cd C:\Users\User\OneSI\frontend
   npm run dev
   ```
2. Brauzerdə `http://localhost:5173` aç, **İdarə paneli** açılırsa — hər şey işləyir.
3. Profil: soldan aşağıda **Daxil ol → Ləman Əliyeva**.
4. Brauzerin miqyası 100–110%, ekran proyektora uyğun.
5. İnternet var (Sİ API üçün lazımdır). Yoxdursa — aşağıdakı «Ehtiyat plan».
6. Təqdimat: `docs\OneSI - Təqdimat.pptx`.

## Slaydlar (~4 dəq)

| Slayd | Nə demək | Vaxt |
|---|---|---|
| 1. OneSI | Komanda, mövzu, bir cümlə | 20 san |
| 2. Problem | Sənədi əl ilə oxumaq, icraçını tapmaq; diplom dublikatı nümunəsi | 40 san |
| 3. Həll | Sİ oxuyur → bölmə + əminlik % → dərkənar layihəsi → bir klik | 40 san |
| 4–5. Texniki yanaşma | Fayl birbaşa oxunur (əlyazma da); iki mərhələ; əminlik bir neçə siqnaldan; düzəlişlərdən öyrənir | 1,5 dəq |
| → **Canlı demo** | aşağıda | 4–5 dəq |
| 7. Sınaq | 480 real arxiv sənədi, 89% dəqiqlik, 92% avtomatik | 40 san |
| 8. BDU-da tətbiq | Sənədlər şöbəsində 1 ay paralel rejim | 30 san |
| 9. Komanda, suallar | | |

## Canlı demo (4–5 dəq)

**A. Sənəd daxil olur və Sİ oxuyur**
1. **Mənim sənədlərim** (Ləman Əliyeva, qeydiyyat): «Yeni daxil olanlar» siyahısı — saytdan və e-poçtdan gələn sənədlər, hər birində bölmə və əminlik.
2. Əlyazma ərizəni aç: **«Ödənişsiz məzuniyyət üçün icazə…» (CamScanner, №11)**. Göstər: solda telefonla çəkilmiş əlyazma, sağda Sİ — İnsan resursları şöbəsi, **95%**, səbəb, xülasə.

**B. Dərkənar zənciri: qeydiyyat → rektor → bölmə → icraçı**
3. Sİ dərkənar layihəsini hazırlayıb: «İcra üçün — Məhlüqə Əfəndiyeva». **Təsdiq et və göndər** → rektora.
4. Profil → **Məleykə Abbaszadə (Rektor)**. Mənim sənədlərim → sənəd gəlib. Kartda böyük **95%**, 2-ci variant, «Sİ təklifi N göndərişin X%-də qəbul olunub». **Təsdiq et və göndər** → Məhlüqə Əfəndiyeva. Status: Yönləndirildi.
5. Profil → **Məhlüqə Əfəndiyeva (İnsan resursları, rəhbər)**. Sİ öz bölməsinin əməkdaşlarını göstərir — birini seç, göndər. Status: İcrada.
6. Kartın altında **Hərəkət zənciri**: kim, kimə, nə vaxt, «✓ Sİ təklifi».

**C. Sİ əmin deyilsə — insan qərar verir, Sİ öyrənir**
7. **Yoxlama növbəsi** → əlyazma, 90° fırlanmış ərizə (№13): Sİ Maliyyə 72%, səbəbləri yazılıb. Bölməni təsdiqlə və ya dəyiş → düzəliş yadda saxlanılır, oxşar sənədlərdə Sİ-yə nümunə olur.

**D. İdarə paneli**
8. «Universitet üçün effekt»: neçə sənəd təhlil olunub, avtomatik payı, əməkdaşların Sİ ilə razılaşma faizi, öyrənilmiş düzəlişlər; bölmələr üzrə qrafik.

**İstəyə görə (vaxt olsa):** Yüklə səhifəsinə `data\docs\Ezamiyyə_HR_və_Maliyyə.docx` at — eyni fayl artıq var, sistem dərhal «dublikat» deyir, Sİ çağırılmır, xərc 0. Yeni sənəd yükləsəniz, təhlil ~5–10 saniyə çəkir.

## Ehtiyat plan

- **İnternet / Sİ işləmir** → yeni sənəd yükləmə. Artıq təhlil olunmuş sənədlərlə (A–D) demo tam işləyir: dərkənar, profillər, zəncir, panel Sİ çağırmır.
- **Server düşdü** → yuxarıdakı əmrlərlə yenidən işə sal (5 saniyə).
- **Baza korlandı / demo «çirkləndi»** → serveri dayandır, `data\onesi_demo_backup.db` faylını `onesi.db` adı ilə kökə köçür, serveri işə sal.
- **Heç nə açılmır** → təqdimatın 6-cı slaydında ekran görüntüsü var.

## Gözlənilən suallar

- **Sİ səhv etsə?** Əminlik 75%-dən aşağıdırsa sənəd özü getmir — Yoxlama növbəsinə düşür. Rektor hər halda təsdiq edir; düzəliş Sİ-yə nümunə olur.
- **Dəqiqlik necə ölçülüb?** BDU arxivinin 480 real sənədi; düzgün cavab — arxivdəki faktiki icraçı (dərkənar zəncirindən). 100 sənədlik seçmədə bölmə 89%.
- **Xərc?** Bir sənəd ~0,1 sent (Claude Haiku 5.5). Eyni fayl ikinci dəfə gəlsə — 0.
- **Məlumat təhlükəsizliyi?** Açarlar yalnız serverdə; hər addım tarixçədə; Sİ provayderi `.env`-də dəyişir. Lokal model variantı sınaqdadır — sənəd universitetdən çıxmır, amma serverdə videokart lazımdır.
- **Niyə 18 bölmə?** BDU-nun real əməkdaş siyahısından və arxivdəki dərkənarlardan götürülüb.
- **E-poçt?** Universitetin poçt qutusu qoşulur; məktub və əlavələr eyni konveyerdən keçir (demo-da avtomatik yoxlama söndürülüb, «Poçtu indi yoxla» düyməsi var).
