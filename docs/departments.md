# Şöbələr (BDU-nun real bölmələri)

Struktur BDU-nun əməkdaşlar siyahısı (306 nəfər, 170 bölmə) və real sənəd dövriyyəsi kartları əsasında qurulub (`data/raw`, 239 sənəd).
Sistem sənədi bölməyə göndərir: kartdakı «İcra üçün» zəncirində sənədi faktiki icra edən sonuncu şəxsin bölməsi.
Siyahıda olmayan şəxslər üçün bölmə sənədlərin mövzusuna görə ehtimal edilib (`data/raw/staff/inferred.csv`) — təşkilatçılarla dəqiqləşdirilməlidir.

Şöbə kodları `data/departments.json` ilə eynidir; süni intellekt icraçını bu kodlara görə seçir.
Hər koda real bölmələr bağlanıb (`units`), məsələn Təsərrüfat şöbəsinə təmir-tikinti, abadlıq və maddi-texniki təchizat sektorları da daxildir.

## Sənədin marşrutu

```
Daxil olan sənəd
  → qeydiyyat (dəftərxana)
  → Rektor («İcra üçün» dərkənarı) → prorektor / mərkəz rəhbəri
      → icraçı bölmə  ← sistem sənədi birbaşa bura göndərir
```

Nümunə: diplomun dublikatı haqqında ərizə əvvəllər Rektor → Tədris mərkəzinin rəhbəri → Təhsil sənədləri şöbəsi yolunu keçirdi.
Sistem onu dərhal **Təhsil sənədləri və elektron məlumatlar şöbəsinə** göndərir — iki ötürmə addımı qısalır.

## Cədvəl

| Kod | Bölmə | Daxil olan real bölmələr | Arxivdə sənəd | Sənədlərin mövzusu |
|---|---|---|---|---|
| HR | İnsan resursları şöbəsi | İnsan resursları şöbəsi | 118 | işdən azadolma, məzuniyyətlər, ezamiyyətlər, kadr əmrləri |
| TEDRIS | Tədrisin təşkili və idarə olunması mərkəzi | + Tədris prosesinin təşkili / idarə olunması şöbələri, Tədrisin idarə edilməsi sektoru | 45 | kreditlərin tanınması, borcların ləğvi, akademik məzuniyyət, təcrübə, qəbul və köçürmə qaydaları |
| XARICI | Xarici tələbələrlə iş şöbəsi | Xarici tələbələrlə iş şöbəsi | 27 | əcnəbilərin qəbulu, magistratura, mübadilə sorğuları (ingilis, türk dillərində) |
| TEHSIL_SENED | Təhsil sənədləri və elektron məlumatlar şöbəsi | Təhsil sənədləri və elektron məlumatlar şöbəsi | 23 | diplom, dublikat, arayış, attestat, transkript |
| ELM | Elmi-təşkilati şöbə | + Elmi fəaliyyətin təşkili və innovasiyalar mərkəzi, Elektron kitabxana, Antiplagiat komissiyası | 7 | konfranslar, əməkdaşlıq təklifləri, kitabxana, plagiat |
| BEYNELXALQ | Beynəlxalq əlaqələr şöbəsi | Beynəlxalq əlaqələr şöbəsi | 4 | mübadilə proqramları, xarici universitetlərlə əməkdaşlıq |
| QIYABI | Qiyabi və Əlavə təhsil şöbəsi | Qiyabi və Əlavə təhsil şöbəsi | 4 | əlavə təhsil, ikinci ali təhsil |
| DOKTORANTURA | Doktorantura şöbəsi | + FD 2.51 Dissertasiya şurası | 3 | doktoranturaya qəbul, xitam, müdafiə şurası |
| MALIYYE | Maliyyə şöbəsi | + Mühasibat uçotu və hesabatı şöbəsi | 3 | müavinətlər, ödənişlər |
| MURACIET | Sənədlər və müraciətlərlə iş şöbəsi | + Müraciətlərlə iş sektoru, Dəftərxana, Arxiv | 3 | rektorun qəbuluna yazılma, vətəndaş müraciətləri |
| TESERRUFAT | Təsərrüfat şöbəsi | + Təmir-tikinti, Abadlıq və təmizlik, Maddi-texniki təchizat, Nəqliyyat | 1 | xidmət təklifləri, təmir, satınalma |
| HUMANITAR | Humanitar məsələlər və gənclər siyasəti şöbəsi | eyni | 1 | tələbə və gənclər layihələri |
| REKTORLUQ | Rəhbərlik (Rektorluq) | Rəhbərlik | 0 | dövlət orqanlarının məktubları, strateji məsələlər |
| MAGISTRATURA | Magistratura şöbəsi | eyni | 0 | yerli abituriyentlərin magistraturaya qəbulu |
| HUQUQ | Hüquq sektoru | eyni | 0 | müqavilələr, iddialar, məhkəmə sənədləri |
| SEHERCIK | Tələbə şəhərciyi | eyni | 0 | yataqxana |
| IT | İnformasiya texnologiyaları mərkəzi | + Rəqəmsallaşma şöbəsi, İT və proqramlaşdırma şöbəsi | 0 | hesablar, parollar, sayt, şəbəkə |
| KARYERA | Karyera və Məzunlarla İş Mərkəzi | + Məzunlarla iş şöbəsi | 0 | vakansiyalar, məzunlar |

Arxivdə sənədi olmayan bölmələr də siyahıdadır: süni intellekt onları təsvirə görə seçə bilir (məsələn, yataqxana haqqında ərizə → Tələbə şəhərciyi).
Fakültələr və kafedralar (təxminən 130 bölmə) hələ ayrıca kod deyil.

## Nişanlama qaydaları

`eval.py` üçün nişanlar `data/build_labels.py` skripti ilə qurulur (fayllar git-də deyil, real adlar var):

1. mövzu qaydası `mövzu:akademik məzuniyyət` → TEDRIS (kartlarda bu əmrlər «Tədris» növlüdür);
2. «İcra üçün» zəncirində ən sonuncu şəxs, kimin bölməsi `data/raw/staff/employees.csv` siyahısında var və `units` ilə koda bağlanıb;
3. olmasa — birinci icraçının kodu (`data/raw/executors.csv`) və ya sənəd növü (`növ:Kadr` → HR, `növ:Tədris` → TEDRIS).

Bölmə dəyişirsə: `data/departments.json` faylında `units` və təsviri düzəldin, sonra `python data/build_labels.py`.
Şöbələr arasındakı sərhəd dəyişirsə, təsviri və `data/rules.json` faylındakı `boundaries_az` qaydalarını da düzəldin, əks halda süni intellekt köhnə təsvirə əsasən seçəcək.
