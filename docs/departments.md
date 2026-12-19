# Отделы и ответственные

Схема составлена по реальным карточкам документооборота БДУ (`data/raw`, 239 документов): кому документ уходил с резолюцией «İcra üçün».
Связь «человек → отдел» — наше предположение по темам документов, кроме TELEBE (решение команды). Должности людей не проверены — уточнить у организаторов.

Коды отделов совпадают с `data/departments.json`, по ним ИИ выбирает исполнителя.

## Схема маршрута

```
Входящий документ
  → регистрация (канцелярия)
  → Rektor: Məleykə Abbaszadə  (резолюция «İcra üçün»)
      ├─ REKTORLUQ   Rektorluq              Ləman Əliyeva
      ├─ TEDRIS      Tədris şöbəsi          — (по типу карточки «Tədris»)
      ├─ TELEBE      Tələbə işləri          Elçin Məmmədov
      ├─ MALIYYE     Maliyyə şöbəsi         Mirzə Mirzəyev
      ├─ HR          İnsan resursları       Məhluqə Əfəndiyeva
      ├─ HUQUQ       Hüquq şöbəsi           — нет данных
      ├─ ELM         Elm şöbəsi             Hüseyn Məmmədov (+4)
      ├─ BEYNELXALQ  Beynəlxalq əlaqələr    Nigar Seyidli (+2)
      └─ TESERRUFAT  Təsərrüfat şöbəsi      — нет данных
```

## Таблица

| Код | Отдел | Кто получал документы | Документов | Какие документы |
|---|---|---|---|---|
| HR | İnsan resursları | Məhluqə Əfəndiyeva; приказы с типом «Kadr» | 98 + 20 | увольнения, отпуска, командировки, приём на работу |
| TELEBE | Tələbə işləri | Elçin Məmmədov; приказы об академотпуске | 36 + 10 | дипломы, справки, аттестаты, транскрипты, приём, академотпуск |
| BEYNELXALQ | Beynəlxalq əlaqələr | Nigar Seyidli, Rauf Həsənov, Şahin Pənahov | 27 + 2 + 1 | иностранные студенты, обмен, приглашения |
| TEDRIS | Tədris şöbəsi | приказы с типом «Tədris»; служебные записки | 20 + 6 | академические долги, кредиты, интерактивные уроки |
| ELM | Elm şöbəsi | Hüseyn Məmmədov, Nigar İsmayılova, Mirnamik Bəşirov, İsmət Bayramov, Yeganə Əliyeva | 6 + 2 + 1 + 1 + 1 | конференции, сотрудничество, докторантура, библиотека |
| MALIYYE | Maliyyə şöbəsi | Mirzə Mirzəyev | 5 | пособия, выплаты |
| REKTORLUQ | Rektorluq | Ləman Əliyeva | 3 | запись на приём к ректору |
| HUQUQ | Hüquq şöbəsi | — | 0 | в данных нет документов |
| TESERRUFAT | Təsərrüfat şöbəsi | — | 0 | в данных нет документов |

## Правила разметки

Разметка для `eval.py` строится скриптом `data/build_labels.py` из `data/raw/executors.csv` (не в git):

- исполнитель → код отдела (таблица выше);
- правило по теме `mövzu:akademik məzuniyyət` → TELEBE, независимо от исполнителя.

Чтобы поменять отдел: исправить `department_code` в `data/raw/executors.csv` и перезапустить `python data/build_labels.py`.
Если меняется граница между отделами — поправить и описание в `data/departments.json`, иначе ИИ будет следовать старому описанию.
