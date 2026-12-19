# Şöbələr və məsul şəxslər

Sxem BDU-nun real sənəd dövriyyəsi kartları əsasında tərtib edilib (`data/raw`, 239 sənəd): sənədin «İcra üçün» dərkənarı ilə kimə göndərildiyi.
«Şəxs → şöbə» əlaqəsi sənədlərin mövzusuna görə bizim ehtimalımızdır (TELEBE istisna — komanda qərarı). Şəxslərin vəzifələri yoxlanılmayıb — təşkilatçılarla dəqiqləşdirilməlidir.

Şöbə kodları `data/departments.json` ilə eynidir; süni intellekt icraçını bu kodlara görə seçir.

## Sənədin marşrutu

```
Daxil olan sənəd
  → qeydiyyat (dəftərxana)
  → Rektor: Məleykə Abbaszadə  («İcra üçün» dərkənarı)
      ├─ REKTORLUQ   Rektorluq              Ləman Əliyeva
      ├─ TEDRIS      Tədris şöbəsi          — (kartdakı «Tədris» növünə görə)
      ├─ TELEBE      Tələbə işləri          Elçin Məmmədov
      ├─ MALIYYE     Maliyyə şöbəsi         Mirzə Mirzəyev
      ├─ HR          İnsan resursları       Məhluqə Əfəndiyeva
      ├─ HUQUQ       Hüquq şöbəsi           — məlumat yoxdur
      ├─ ELM         Elm şöbəsi             Hüseyn Məmmədov (+4)
      ├─ BEYNELXALQ  Beynəlxalq əlaqələr    Nigar Seyidli (+2)
      └─ TESERRUFAT  Təsərrüfat şöbəsi      — məlumat yoxdur
```

## Cədvəl

| Kod | Şöbə | Sənədləri alan şəxslər | Sənəd sayı | Sənədlərin mövzusu |
|---|---|---|---|---|
| HR | İnsan resursları | Məhluqə Əfəndiyeva; «Kadr» növlü əmrlər | 98 + 20 | işdən azadolma, məzuniyyətlər, ezamiyyətlər, işə qəbul |
| TELEBE | Tələbə işləri | Elçin Məmmədov | 36 | diplom, arayış, attestat, transkript, qəbul |
| BEYNELXALQ | Beynəlxalq əlaqələr | Nigar Seyidli, Rauf Həsənov, Şahin Pənahov | 27 + 2 + 1 | əcnəbi tələbələr, mübadilə, dəvətlər |
| TEDRIS | Tədris şöbəsi | «Tədris» növlü əmrlər; xidməti məlumatlar | 36 | kreditlərin tanınması, akademik borcların ləğvi, akademik məzuniyyət, təcrübə, interaktiv dərslər |
| ELM | Elm şöbəsi | Hüseyn Məmmədov, Nigar İsmayılova, Mirnamik Bəşirov, İsmət Bayramov, Yeganə Əliyeva | 6 + 2 + 1 + 1 + 1 | konfranslar, əməkdaşlıq, doktorantura, kitabxana |
| MALIYYE | Maliyyə şöbəsi | Mirzə Mirzəyev | 5 | müavinətlər, ödənişlər |
| REKTORLUQ | Rektorluq | Ləman Əliyeva | 3 | rektorun qəbuluna yazılma |
| HUQUQ | Hüquq şöbəsi | — | 0 | məlumatlarda sənəd yoxdur |
| TESERRUFAT | Təsərrüfat şöbəsi | — | 0 | məlumatlarda sənəd yoxdur |

## Nişanlama qaydaları

`eval.py` üçün nişanlar `data/build_labels.py` skripti ilə `data/raw/executors.csv` faylından qurulur (git-də deyil):

- icraçı → şöbə kodu (yuxarıdakı cədvəl);
- mövzu qaydası `mövzu:akademik məzuniyyət` → TEDRIS, icraçıdan asılı olmayaraq (kartlarda bu əmrlər «Tədris» növlüdür).

Şöbəni dəyişmək üçün: `data/raw/executors.csv` faylında `department_code` sütununu düzəldin və `python data/build_labels.py` əmrini yenidən işə salın.
Şöbələr arasındakı sərhəd dəyişirsə, `data/departments.json` faylındakı təsviri də düzəldin, əks halda süni intellekt köhnə təsvirə əsasən seçəcək.
