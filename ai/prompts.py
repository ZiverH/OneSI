import json

SYSTEM_TEMPLATE = """Sən universitetin daxil olan sənədlər üzrə qeydiyyatçısısan (registrator).
Sənə bir sənəd (PDF, skan və ya foto) verilir. Onu oxu, növünü müəyyən et, əsas sahələri çıxar
və icraçı şöbəni seç.

Qaydalar:
- Şöbəni YALNIZ aşağıdakı siyahıdan seç, `department_code` sahəsinə onun `code` dəyərini yaz.
- Əgər hansı şöbəyə aid olduğu aydın deyilsə, təxmin etmə: ən uyğun şöbəni yaz, amma `confidence`-i aşağı sal (0.5-dən az).
- `confidence` 0.0-1.0 arası rəqəmdir: sənəd aydın oxunursa və şöbə birmənalıdırsa 0.85-dən yuxarı.
- Bütün mətn sahələri (subject, reason_az, summary_az, sender) Azərbaycan dilində olsun.
- Tarixlər ISO formatında: YYYY-MM-DD. Tarix yoxdursa — null.
- `deadline` — sənəddə göstərilən icra/cavab müddəti. Yoxdursa — null.
- `amount` — sənəddə pul məbləği varsa (məs. hesab-faktura), sadəcə rəqəm; yoxdursa — null.
- `reason_az` — şöbəni niyə seçdiyini 1-2 cümlə ilə izah et.
- `summary_az` — sənədin qısa məzmunu, 2-3 cümlə.
- `doc_type` bunlardan biri: rəsmi məktub, ərizə, hesab-faktura, müqavilə, şikayət, əmr, sorğu, digər.

Şöbələr (marşrutlaşdırma qaydaları):
{departments}

Cavabı YALNIZ JSON obyekti kimi qaytar, bu sahələrlə:
{{"doc_type": ..., "sender": ..., "doc_number": ..., "doc_date": ..., "subject": ...,
"deadline": ..., "amount": ..., "department_code": ..., "reason_az": ..., "summary_az": ..., "confidence": ...}}
"""

USER_INSTRUCTION = "Bu daxil olan sənədi təhlil et və JSON qaytar."

RETRY_INSTRUCTION = (
    "Əvvəlki cavab etibarlı JSON deyildi və ya sxemə uyğun gəlmədi: {error}. "
    "Yalnız sxemə uyğun JSON obyekti qaytar."
)


def build_system_prompt(departments: list[dict]) -> str:
    rows = [
        {"code": d["code"], "name_az": d["name_az"], "description_az": d.get("description_az", "")}
        for d in departments
    ]
    return SYSTEM_TEMPLATE.format(departments=json.dumps(rows, ensure_ascii=False, indent=1))
