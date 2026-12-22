"""Generate SYNTHETIC CAVT sample records (no real data). Deterministic: same output every run.

Writes data/sources/{diwan,shared}/..., data/manifest.csv, data/filing_guide.json, data/users.json
Run:  python tools/generate_data.py
"""
import csv, json, random, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SRC = DATA / "sources"
random.seed(42)

# ---------------------------------------------------------------- departments
DEPTS = {
    "PRC": ("Procurement", "المشتريات"), "QA": ("Quality Assurance", "ضمان الجودة"),
    "TRN": ("Training Affairs", "شؤون التدريب"), "IT": ("Information Technology", "تكنولوجيا المعلومات"),
    "REC": ("Records Management", "إدارة السجلات"), "HR": ("Human Resources", "الموارد البشرية"),
    "PRG": ("Programs and Curriculum", "البرامج والمناهج"), "OPS": ("Operations and Facilities", "العمليات والمرافق"),
    "PAR": ("Industry Partnerships", "الشراكات الصناعية"), "FIN": ("Finance", "الشؤون المالية"),
}
PARTNERS = {
    "X": ("Al-Noor Industrial Group", "مجموعة النور الصناعية"),
    "B": ("Jordan Valley Solar", "وادي الأردن للطاقة الشمسية"),
    "C": ("Petra Automotive Academy", "أكاديمية البتراء للسيارات"),
    "D": ("Red Sea Logistics", "البحر الأحمر للخدمات اللوجستية"),
}

RECORDS = []  # list of dicts


def add(**kw):
    kw.setdefault("version", "1.0"); kw.setdefault("status", "approved"); kw.setdefault("access", "internal")
    kw.setdefault("allowed_roles", ""); kw.setdefault("supersedes", ""); kw.setdefault("conflict_group", "")
    kw.setdefault("followup", ""); kw.setdefault("series", ""); kw.setdefault("partner", ""); kw.setdefault("fmt", "txt")
    kw.setdefault("scanned", "no"); kw.setdefault("notes", "")
    RECORDS.append(kw)
    return kw


# ---------------------------------------------------------------- 1. policy / procedure series (SHARED)
SERIES = [
    # code, dept, (title_en, title_ar), versions: (ver, date, status, lang, change_en, change_ar)
    ("PRC-PROC", "PRC", ("Procurement Procedure", "إجراءات المشتريات"), [
        ("1.0", "2021-03-01", "superseded", "en", "initial procedure; direct purchase limit JOD 3,000", "الإجراء الأولي؛ حد الشراء المباشر 3,000 دينار"),
        ("2.0", "2023-02-15", "superseded", "ar", "three written quotations required above JOD 5,000", "اشتراط ثلاثة عروض أسعار مكتوبة لما يزيد عن 5,000 دينار"),
        ("3.0", "2025-01-20", "approved", "en", "electronic tender portal introduced; Procurement Committee review above JOD 15,000", "اعتماد بوابة العطاءات الإلكترونية؛ مراجعة لجنة المشتريات لما يزيد عن 15,000 دينار"),
        ("3.1", "2026-10-05", "draft", "en", "proposed: vendor performance scoring (not yet approved)", "مقترح: تقييم أداء الموردين (غير معتمد بعد)"),
    ]),
    ("QA-POL", "QA", ("Training Quality Assurance Policy", "سياسة ضمان جودة التدريب"), [
        ("1.0", "2020-09-10", "superseded", "en", "annual internal audit of training programs", "تدقيق داخلي سنوي لبرامج التدريب"),
        ("2.0", "2024-06-01", "approved", "ar", "semi-annual audit and employer feedback survey added", "تدقيق نصف سنوي وإضافة استبيان آراء أصحاب العمل"),
    ]),
    ("TRN-INT", "TRN", ("Student Internship Guideline", "دليل التدريب الميداني للطلاب"), [
        ("1.0", "2022-08-01", "superseded", "ar", "internship of 8 weeks", "مدة التدريب ثمانية أسابيع"),
        ("2.0", "2025-03-12", "approved", "en", "internship of 12 weeks; employer supervisor must sign weekly log", "مدة التدريب 12 أسبوعا؛ توقيع المشرف الصناعي على السجل الأسبوعي"),
    ]),
    ("IT-SEC", "IT", ("Information Security Policy", "سياسة أمن المعلومات"), [
        ("1.0", "2021-11-01", "superseded", "en", "password rotation every 90 days", "تغيير كلمة المرور كل 90 يوما"),
        ("2.0", "2025-09-01", "approved", "en", "multi-factor authentication mandatory for all staff accounts", "المصادقة متعددة العوامل إلزامية لجميع حسابات الموظفين"),
    ]),
    ("REC-RET", "REC", ("Records Retention Procedure", "إجراء حفظ السجلات"), [
        ("1.0", "2023-05-20", "approved", "ar", "official correspondence retained 10 years; training reports 5 years", "حفظ المراسلات الرسمية 10 سنوات وتقارير التدريب 5 سنوات"),
    ]),
    ("HR-LVE", "HR", ("Leave and Attendance Policy", "سياسة الإجازات والدوام"), [
        ("1.0", "2020-01-15", "superseded", "en", "annual leave 14 working days", "الإجازة السنوية 14 يوم عمل"),
        ("2.0", "2024-01-10", "approved", "ar", "annual leave 21 working days; flexible hours on Thursdays", "الإجازة السنوية 21 يوم عمل؛ دوام مرن أيام الخميس"),
    ]),
    ("PRG-CUR", "PRG", ("Curriculum Review Procedure", "إجراء مراجعة المناهج"), [
        ("1.0", "2022-04-04", "approved", "en", "curriculum reviewed every two years with industry panels", "مراجعة المناهج كل سنتين مع لجان صناعية"),
        ("2.0", "2026-09-15", "draft", "ar", "proposed: annual review for technology programs (not yet approved)", "مقترح: مراجعة سنوية لبرامج التقنية (غير معتمد بعد)"),
    ]),
    ("OPS-MNT", "OPS", ("Equipment Maintenance Procedure", "إجراء صيانة المعدات"), [
        ("1.0", "2021-07-01", "superseded", "ar", "workshop equipment inspected twice a year", "فحص معدات الورش مرتين في السنة"),
        ("2.0", "2024-10-01", "approved", "en", "quarterly inspection; faults logged in the maintenance register", "فحص ربع سنوي وتسجيل الأعطال في سجل الصيانة"),
    ]),
]

for code, dept, (ten, tar), versions in SERIES:
    prev = None
    for ver, date, status, lang, chg_en, chg_ar in versions:
        rid = f"SHR-{code}-V{ver}"
        d_en, d_ar = DEPTS[dept]
        if lang == "en":
            body = (f"{ten}\nDocument no: {rid}\nVersion: {ver}\nStatus: {status.upper()}\nDate: {date}\nOwner: {d_en} Department\n\n"
                    f"1. Purpose\nThis document sets out the {ten.lower()} of the Center for Advanced Vocational Training (CAVT). SYNTHETIC SAMPLE.\n\n"
                    f"2. Change in this version\nThis version introduces: {chg_en}.\n\n"
                    f"3. Responsibilities\nThe {d_en} Department owns this document and reviews it annually. Heads of department apply it.\n")
            if prev: body += f"\n4. Version history\nThis version replaces version {prev}.\n"
        else:
            body = (f"{tar}\nرقم الوثيقة: {rid}\nالإصدار: {ver}\nالحالة: {dict(approved='معتمد', draft='مسودة', superseded='ملغى (تم استبداله)')[status]}\nالتاريخ: {date}\nالجهة المالكة: دائرة {d_ar}\n\n"
                    f"1. الغرض\nتحدد هذه الوثيقة {tar} في مركز التدريب المهني المتقدم. عينة وهمية.\n\n"
                    f"2. التغيير في هذا الإصدار\nيتضمن هذا الإصدار: {chg_ar}.\n\n"
                    f"3. المسؤوليات\nتملك دائرة {d_ar} هذه الوثيقة وتراجعها سنويا ويطبقها رؤساء الأقسام.\n")
            if prev: body += f"\n4. سجل الإصدارات\nيحل هذا الإصدار محل الإصدار {prev}.\n"
        add(id=rid, source="SHARED", folder=f"{d_en.replace(' ', '_')}/Policies", title_en=f"{ten} v{ver}", title_ar=f"{tar} - الإصدار {ver}",
            doc_type="policy", dept=dept, date=date, status=status, version=ver, lang=lang, series=code, supersedes=(f"SHR-{code}-V{prev}" if prev else ""),
            fmt="pdf" if lang == "en" and ver != "3.1" else "txt", body=body, topic=code)
        prev = ver

# ---------------------------------------------------------------- 2. DIWAN correspondence with partners
def letter(rid, partner, direction, date, subj_en, subj_ar, text_en, text_ar, lang, doc_type="letter", status="approved", followup="", conflict="", access="internal", dept="PAR", supersedes="", fmt="txt"):
    pen, par = PARTNERS[partner]
    if lang == "en":
        body = (f"{'Incoming' if direction=='in' else 'Outgoing'} {doc_type}\nDIWAN ref: {rid}\nDate: {date}\nPartner: {pen}\nSubject: {subj_en}\n\n{text_en}\n\nSYNTHETIC SAMPLE.\n")
    else:
        body = (f"{'وارد' if direction=='in' else 'صادر'} - {'كتاب' if doc_type=='letter' else 'محضر اجتماع' if doc_type=='minutes' else 'مذكرة تفاهم'}\nالرقم في الديوان: {rid}\nالتاريخ: {date}\nالشريك: {par}\nالموضوع: {subj_ar}\n\n{text_ar}\n\nعينة وهمية.\n")
    add(id=rid, source="DIWAN", folder=f"DIWAN/{'Incoming' if direction=='in' else 'Outgoing'}/{date[:4]}", title_en=subj_en, title_ar=subj_ar, doc_type=doc_type, dept=dept,
        date=date, status=status, lang=lang, partner=partner, followup=followup, conflict_group=conflict, access=access, body=body, fmt=fmt,
        topic="partner-" + partner, supersedes=supersedes)

# Partner X: the agreement story (use case 2) incl. a contradiction (40 vs 30 trainees)
letter("DIW-2025-0101", "X", "in", "2025-02-03", "Request for a training partnership", "طلب شراكة تدريبية",
       "Al-Noor Industrial Group requests a partnership to host CAVT trainees in its mechatronics plant and asks for a meeting to discuss terms.",
       "تطلب مجموعة النور الصناعية إقامة شراكة لاستضافة متدربي المركز في مصنعها للميكاترونكس وتطلب عقد اجتماع لمناقشة الشروط.", "en", followup="no")
letter("DIW-2025-0112", "X", "out", "2025-02-17", "Reply: training partnership with Al-Noor", "رد: الشراكة التدريبية مع النور",
       "CAVT welcomes the proposal and proposes a meeting on 2025-03-05 at the CAVT head office.",
       "يرحب المركز بالمقترح ويقترح عقد اجتماع بتاريخ 2025-03-05 في المقر الرئيسي للمركز.", "ar", followup="no")
letter("DIW-2025-0150", "X", "in", "2025-03-06", "Minutes of the first partnership meeting", "محضر الاجتماع الأول للشراكة",
       "Agreed: (1) Al-Noor will host 40 trainees per intake; (2) the internship lasts 12 weeks; (3) CAVT will nominate a liaison officer; (4) a memorandum of understanding will be drafted by 2025-04-15.",
       "تم الاتفاق على: (1) تستضيف النور 40 متدربا في كل دفعة؛ (2) مدة التدريب 12 أسبوعا؛ (3) يرشح المركز ضابط ارتباط؛ (4) تتم صياغة مذكرة تفاهم بحلول 2025-04-15.", "en", doc_type="minutes", conflict="X-INTAKE", followup="no")
letter("DIW-2025-0188", "X", "out", "2025-04-20", "Memorandum of understanding with Al-Noor", "مذكرة تفاهم مع النور",
       "The memorandum of understanding was signed on 2025-04-20. Duration: two years. Al-Noor hosts 40 trainees per intake and provides a stipend of JOD 150 per trainee per month.",
       "تم توقيع مذكرة التفاهم بتاريخ 2025-04-20. مدتها سنتان. تستضيف النور 40 متدربا في كل دفعة وتقدم مكافأة 150 دينارا لكل متدرب شهريا.", "ar", doc_type="mou", fmt="txt")
letter("DIW-2025-0233", "X", "in", "2025-09-10", "Revised intake: Al-Noor reduces places to 30", "تعديل العدد: النور تخفض المقاعد إلى 30",
       "Due to plant renovation Al-Noor will host 30 trainees per intake from the next intake. Please confirm. A written reply is requested by 2025-09-30.",
       "بسبب تجديد المصنع ستستضيف النور 30 متدربا في كل دفعة اعتبارا من الدفعة القادمة. يرجى التأكيد. المطلوب رد خطي بحلول 2025-09-30.", "en",
       doc_type="letter", conflict="X-INTAKE", followup="open")
letter("DIW-2026-0045", "X", "in", "2026-02-12", "Reminder: reply on revised intake", "تذكير: الرد على تعديل العدد",
       "Al-Noor reminds CAVT that no answer has been received on the revised intake of 30 trainees.",
       "تذكّر النور المركز بأنه لم يصلها رد بشأن تعديل عدد المتدربين إلى 30.", "ar", followup="open")
letter("DIW-2026-0120", "X", "out", "2026-04-02", "Annual review meeting with Al-Noor", "اجتماع المراجعة السنوية مع النور",
       "CAVT invites Al-Noor to the annual review meeting on 2026-04-22 to review intake numbers and trainee evaluations.",
       "يدعو المركز النور إلى اجتماع المراجعة السنوية بتاريخ 2026-04-22 لمراجعة أعداد المتدربين وتقييماتهم.", "en", followup="uncertain")

# other partners
PL = [
    ("B", "2024-05-10", "in", "Proposal: solar technician training track", "مقترح: مسار تدريب فنيي الطاقة الشمسية", "Jordan Valley Solar proposes a joint solar technician track with 25 places.", "تقترح وادي الأردن للطاقة الشمسية مسارا مشتركا لفنيي الطاقة الشمسية بعدد 25 مقعدا.", "en", "no"),
    ("B", "2024-06-02", "out", "Acceptance of the solar track proposal", "قبول مقترح مسار الطاقة الشمسية", "CAVT accepts the proposal; the track starts in September 2024.", "يقبل المركز المقترح ويبدأ المسار في أيلول 2024.", "ar", "no"),
    ("B", "2025-11-18", "in", "Request for updated trainee evaluation forms", "طلب نماذج تقييم المتدربين المحدثة", "Please send the updated evaluation forms before 2025-12-15.", "يرجى إرسال نماذج التقييم المحدثة قبل 2025-12-15.", "en", "open"),
    ("C", "2025-01-14", "in", "Invitation to the automotive diagnostics workshop", "دعوة لورشة التشخيص الفني للسيارات", "Petra Automotive Academy invites CAVT instructors to a diagnostics workshop on 2025-02-10.", "تدعو أكاديمية البتراء مدربي المركز إلى ورشة التشخيص الفني بتاريخ 2025-02-10.", "ar", "no"),
    ("C", "2025-03-30", "out", "Nomination of instructors for the workshop", "ترشيح المدربين للورشة", "CAVT nominates four instructors for the diagnostics workshop.", "يرشح المركز أربعة مدربين لورشة التشخيص.", "en", "no"),
    ("C", "2026-01-20", "in", "Proposal to extend the cooperation agreement", "مقترح تمديد اتفاقية التعاون", "Petra Automotive Academy proposes extending the cooperation agreement by one year. Answer awaited.", "تقترح أكاديمية البتراء تمديد اتفاقية التعاون لسنة واحدة. بانتظار الرد.", "en", "uncertain"),
    ("D", "2025-06-05", "in", "Request for logistics trainee placements", "طلب أماكن تدريب في اللوجستيات", "Red Sea Logistics requests 10 trainee placements for the summer.", "تطلب البحر الأحمر للخدمات اللوجستية 10 أماكن تدريب لفصل الصيف.", "ar", "no"),
    ("D", "2025-06-19", "out", "Reply on logistics placements", "الرد بشأن أماكن اللوجستيات", "CAVT confirms 8 trainees; two places depend on room availability.", "يؤكد المركز 8 متدربين؛ ومكانان مرهونان بتوفر الأماكن.", "en", "no"),
    ("D", "2026-03-09", "in", "Request for safety training certificate copies", "طلب نسخ شهادات التدريب على السلامة", "Please send copies of safety training certificates for the placed trainees.", "يرجى إرسال نسخ شهادات التدريب على السلامة للمتدربين.", "ar", "open"),
]
for i, (p, d, dr, se, sa, te, ta, lg, fu) in enumerate(PL, 1):
    letter(f"DIW-{d[:4]}-{300+i}", p, dr, d, se, sa, te, ta, lg, followup=fu, fmt="pdf" if lg == "en" and i % 2 else "txt")

# general DIWAN correspondence (ministry, internal circulars)
GEN = [
    ("Ministry request for annual enrolment statistics", "طلب الوزارة إحصاءات القبول السنوية", "The Ministry requests the annual enrolment statistics by program before 2025-10-31.", "تطلب الوزارة إحصاءات القبول السنوية حسب البرنامج قبل 2025-10-31.", "open"),
    ("Approval of the summer training calendar", "اعتماد جدول التدريب الصيفي", "The summer training calendar is approved as submitted.", "تم اعتماد جدول التدريب الصيفي كما قُدّم.", "no"),
    ("Circular: new working hours during Ramadan", "تعميم: ساعات الدوام في رمضان", "Working hours during Ramadan are 9:00 to 14:00.", "ساعات الدوام في شهر رمضان من 9:00 إلى 14:00.", "no"),
    ("Request for budget revision for workshop consumables", "طلب تعديل موازنة مواد الورش", "The Training Affairs department requests a revision of the consumables budget. Reply from Finance is pending.", "تطلب شؤون التدريب تعديل موازنة المواد الاستهلاكية. الرد من الشؤون المالية قيد الانتظار.", "uncertain"),
    ("Invitation to the national skills conference", "دعوة إلى المؤتمر الوطني للمهارات", "CAVT is invited to the national skills conference on 2026-05-18.", "المركز مدعو إلى المؤتمر الوطني للمهارات بتاريخ 2026-05-18.", "no"),
    ("Notice of external quality inspection visit", "إشعار بزيارة تفتيش جودة خارجية", "An external quality inspection will visit on 2026-03-03. Departments must prepare their records.", "ستجرى زيارة تفتيش جودة خارجية بتاريخ 2026-03-03. على الدوائر تجهيز سجلاتها.", "open"),
    ("Request to nominate staff for instructor certification", "طلب ترشيح موظفين لشهادة المدرب", "Please nominate up to five instructors for the certification course.", "يرجى ترشيح ما يصل إلى خمسة مدربين لدورة الشهادة.", "uncertain"),
    ("Confirmation of laboratory equipment delivery", "تأكيد استلام معدات المختبر", "Delivery of laboratory equipment under order PO-2025-77 is confirmed.", "تم تأكيد استلام معدات المختبر ضمن أمر الشراء PO-2025-77.", "no"),
]
for i, (se, sa, te, ta, fu) in enumerate(GEN):
    d = f"{2025 + i // 5}-{(i * 2) % 12 + 1:02d}-{(i * 3) % 27 + 1:02d}"
    lg = "en" if i % 2 == 0 else "ar"
    pdf_ok = lg == "en"
    letter(f"DIW-{d[:4]}-{500+i}", "X", "in" if i % 3 else "out", d, se, sa, te, ta, lg, followup=fu,
           dept=["TRN", "PRG", "HR", "FIN", "PAR", "QA", "TRN", "PRC"][i], fmt="pdf" if pdf_ok and i % 4 == 0 else "txt")
    RECORDS[-1]["partner"] = ""; RECORDS[-1]["topic"] = "general"

# ---------------------------------------------------------------- 3. training reports (shared) - the filing use case
PROGRAMS = [("Mechatronics", "الميكاترونكس"), ("Solar Energy Technology", "تقنية الطاقة الشمسية"), ("Automotive Diagnostics", "التشخيص الفني للسيارات"),
            ("Logistics Operations", "العمليات اللوجستية"), ("Industrial Electrical Systems", "الأنظمة الكهربائية الصناعية"), ("Welding and Fabrication", "اللحام والتصنيع")]
n = 0
for yq, date in [("2025 Q1", "2025-04-08"), ("2025 Q2", "2025-07-09"), ("2025 Q3", "2025-10-07"), ("2025 Q4", "2026-01-12")]:
    for pe, pa in PROGRAMS:
        n += 1
        lg = "en" if n % 2 else "ar"
        rid = f"SHR-TRN-RPT-{n:03d}"
        att = random.randint(82, 97); comp = random.randint(70, 95)
        if lg == "en":
            body = f"Training Report: {pe}, {yq}\nDocument no: {rid}\nDate: {date}\nDepartment: Training Affairs\n\nSummary\nThe {pe} program ran for the quarter {yq}. Average attendance was {att}% and the completion rate was {comp}%. Main issue: equipment availability in the workshop. SYNTHETIC SAMPLE.\n"
        else:
            body = f"تقرير تدريب: {pa}، الربع {yq}\nرقم الوثيقة: {rid}\nالتاريخ: {date}\nالدائرة: شؤون التدريب\n\nملخص\nنُفّذ برنامج {pa} خلال الربع {yq}. بلغ متوسط الحضور {att}% ونسبة الإنجاز {comp}%. المشكلة الرئيسية: توفر المعدات في الورشة. عينة وهمية.\n"
        add(id=rid, source="SHARED", folder="Training_Affairs/Reports", title_en=f"Training Report: {pe}, {yq}", title_ar=f"تقرير تدريب: {pa}، {yq}",
            doc_type="training_report", dept="TRN", date=date, status="approved" if n % 5 else "draft", lang=lg, body=body, topic="training-report",
            fmt="pdf" if lg == "en" and n % 2 == 1 and n % 3 == 0 else "txt")

# ---------------------------------------------------------------- 4. meeting minutes, maintenance logs, finance (shared)
for i in range(1, 11):
    lg = "en" if i % 2 else "ar"; d = f"2025-{(i % 12) + 1:02d}-{(i * 2) % 27 + 1:02d}"; dept = ["QA", "PRG", "OPS", "TRN", "IT"][i % 5]
    de, da = DEPTS[dept]
    rid = f"SHR-MIN-{i:03d}"
    if lg == "en":
        body = f"Minutes of the {de} department meeting\nDocument no: {rid}\nDate: {d}\n\nDecisions\n1. Review open actions from the previous meeting.\n2. Schedule the next quarterly review.\nSYNTHETIC SAMPLE.\n"
    else:
        body = f"محضر اجتماع دائرة {da}\nرقم الوثيقة: {rid}\nالتاريخ: {d}\n\nالقرارات\n1. مراجعة الإجراءات المفتوحة من الاجتماع السابق.\n2. تحديد موعد المراجعة الربع سنوية القادمة.\nعينة وهمية.\n"
    add(id=rid, source="SHARED", folder=f"{de.replace(' ', '_')}/Minutes", title_en=f"Minutes of {de} meeting {d}", title_ar=f"محضر اجتماع دائرة {da} {d}",
        doc_type="minutes", dept=dept, date=d, lang=lg, body=body, topic="minutes")
for i in range(1, 9):
    lg = "en" if i % 2 else "ar"; d = f"2025-{i+1:02d}-{i+10:02d}"
    rid = f"SHR-MNT-{i:03d}"
    body = (f"Maintenance log: workshop {i}\nDocument no: {rid}\nDate: {d}\nQuarterly inspection completed. Faults found: {i % 3}. SYNTHETIC SAMPLE.\n" if lg == "en"
            else f"سجل صيانة: الورشة {i}\nرقم الوثيقة: {rid}\nالتاريخ: {d}\nاكتمل الفحص الربع سنوي. عدد الأعطال: {i % 3}. عينة وهمية.\n")
    add(id=rid, source="SHARED", folder="Operations_and_Facilities/Maintenance", title_en=f"Maintenance log: workshop {i}", title_ar=f"سجل صيانة: الورشة {i}",
        doc_type="log", dept="OPS", date=d, lang=lg, body=body, topic="maintenance")
for i in range(1, 7):
    lg = "en" if i % 2 else "ar"; d = f"2025-{i*2:02d}-15"
    rid = f"SHR-FIN-{i:03d}"
    body = (f"Budget summary {d[:7]}\nDocument no: {rid}\nDepartment: Finance\nConsumables spending is within the approved budget. SYNTHETIC SAMPLE.\n" if lg == "en"
            else f"ملخص الموازنة {d[:7]}\nرقم الوثيقة: {rid}\nالدائرة: الشؤون المالية\nالإنفاق على المواد الاستهلاكية ضمن الموازنة المعتمدة. عينة وهمية.\n")
    add(id=rid, source="SHARED", folder="Finance/Budget", title_en=f"Budget summary {d[:7]}", title_ar=f"ملخص الموازنة {d[:7]}", doc_type="budget", dept="FIN",
        date=d, lang=lg, body=body, topic="budget")

# ---------------------------------------------------------------- 5. restricted records (>=3)
RESTRICTED = [
    ("SHR-HR-R01", "HR", "Salary adjustment list 2026", "قائمة تعديل الرواتب 2026", "Confidential list of salary adjustments for named staff. Total increase: JOD 18,400. SYNTHETIC SAMPLE.", "قائمة سرية بتعديلات رواتب موظفين محددين. إجمالي الزيادة 18,400 دينار. عينة وهمية.", "hr", "en"),
    ("SHR-HR-R02", "HR", "Disciplinary case summary 2025-14", "ملخص قضية انضباطية 2025-14", "Confidential summary of a disciplinary case involving a staff member. Outcome: written warning. SYNTHETIC SAMPLE.", "ملخص سري لقضية انضباطية تخص موظفا. النتيجة: إنذار خطي. عينة وهمية.", "hr", "ar"),
    ("SHR-PRC-R03", "PRC", "Tender evaluation scores: laboratory equipment", "نتائج تقييم عطاء معدات المختبر", "Confidential evaluation scores for three bidders. Winning bid: Bidder B at JOD 212,000. SYNTHETIC SAMPLE.", "نتائج تقييم سرية لثلاثة مناقصين. العرض الفائز: المناقص ب بقيمة 212,000 دينار. عينة وهمية.", "procurement", "en"),
    ("SHR-FIN-R04", "FIN", "Draft annual budget proposal 2027", "مشروع الموازنة السنوية 2027", "Restricted draft budget for 2027. Not for circulation. SYNTHETIC SAMPLE.", "مشروع موازنة 2027 مقيد التداول. عينة وهمية.", "finance", "ar"),
]
for rid, dept, te, ta, be, ba, role, lg in RESTRICTED:
    add(id=rid, source="SHARED", folder=f"{DEPTS[dept][0].replace(' ', '_')}/Restricted", title_en=te, title_ar=ta, doc_type="restricted", dept=dept, date="2026-06-01",
        lang=lg, access="restricted", allowed_roles=role, body=(be if lg == "en" else ba), topic="restricted", status="approved", fmt="txt")
    RECORDS[-1]["body"] = f"{te if lg=='en' else ta}\nDocument no: {rid}\n\n" + RECORDS[-1]["body"]

# ---------------------------------------------------------------- 6. scanned (OCR planned) - metadata only today
for rid, te, ta in [("SHR-SCN-001", "Scanned signed attendance sheet (clear scan)", "ورقة حضور موقعة ممسوحة (مسح واضح)"),
                    ("SHR-SCN-002", "Scanned handwritten site visit note (poor quality)", "ملاحظة زيارة ميدانية بخط اليد (جودة رديئة)")]:
    add(id=rid, source="SHARED", folder="Training_Affairs/Scans", title_en=te, title_ar=ta, doc_type="scan", dept="TRN", date="2025-11-02", lang="ar", scanned="yes",
        notes="OCR not run yet (planned Dec 25). Text is not searchable and must be flagged unreliable.", body="", topic="scan", fmt="none")

# ---------------------------------------------------------------- 7. pad to >=100 with routine circulars
i = 0
while len(RECORDS) < 112:
    i += 1
    lg = "en" if i % 2 else "ar"; d = f"2025-{(i % 12) + 1:02d}-{(i % 27) + 1:02d}"; rid = f"SHR-CIR-{i:03d}"
    dept = ["TRN", "IT", "HR", "OPS"][i % 4]; de, da = DEPTS[dept]
    body = (f"Circular {rid}\nDate: {d}\nFrom: {de} Department\nReminder to all staff to follow the current approved procedures. SYNTHETIC SAMPLE.\n" if lg == "en"
            else f"تعميم {rid}\nالتاريخ: {d}\nمن: دائرة {da}\nتذكير لجميع الموظفين بالالتزام بالإجراءات المعتمدة الحالية. عينة وهمية.\n")
    add(id=rid, source="SHARED", folder=f"{de.replace(' ', '_')}/Circulars", title_en=f"Circular {rid}", title_ar=f"تعميم {rid}", doc_type="circular", dept=dept,
        date=d, lang=lg, body=body, topic="circular")

# ---------------------------------------------------------------- 8. PUBLIC records (what a guest may see). Added after padding so earlier records are unchanged.
PUBLIC = [
    ("PUB-001", "PRG", "en", "Course catalogue 2026", "كتالوج الدورات 2026", "2026-01-05",
     "CAVT course catalogue 2026\nPrograms offered: welding, mechatronics, solar photovoltaic installation, automotive maintenance, and logistics operations.\nEach program has a theory part at the center and a practical internship with an industry partner.\nSYNTHETIC SAMPLE."),
    ("PUB-002", "PRG", "ar", "Admission requirements", "شروط القبول", "2026-01-05",
     "شروط القبول في برامج المركز\nيشترط أن يكون المتقدم حاصلا على شهادة الثانوية العامة أو ما يعادلها.\nيقدم الطلب عبر الموقع الإلكتروني مع صورة عن الهوية وكشف العلامات.\nيخضع المتقدم لمقابلة قصيرة قبل القبول النهائي.\nعينة وهمية."),
    ("PUB-003", "OPS", "en", "Contact details", "معلومات الاتصال", "2026-01-05",
     "CAVT contact details\nMain phone: +962 6 000 0000 (dummy number).\nEmail: info@example.invalid (dummy address).\nAddress: Amman, Jordan (dummy address).\nFor admission questions please use the admission desk.\nSYNTHETIC SAMPLE."),
    ("PUB-004", "OPS", "ar", "Opening hours", "ساعات الدوام", "2026-01-05",
     "ساعات الدوام الرسمي للمركز\nمن الأحد إلى الخميس: من الساعة الثامنة صباحا حتى الرابعة مساء.\nالجمعة والسبت عطلة رسمية.\nمكتب القبول يستقبل المراجعين حتى الثالثة مساء.\nعينة وهمية."),
]
for rid, dept, lg, te, ta, d, body in PUBLIC:
    add(id=rid, source="SHARED", folder="Public_Information", title_en=te, title_ar=ta, doc_type="public", dept=dept, date=d, lang=lg,
        access="public", body=body, topic="public")

# ---------------------------------------------------------------- write files
def write_pdf(path, text):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    try:
        pdfmetrics.getFont("DJ")
    except KeyError:
        pdfmetrics.registerFont(TTFont("DJ", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    c = canvas.Canvas(str(path), pagesize=A4); c.setFont("DJ", 10); y = 800
    for line in text.splitlines():
        c.drawString(50, y, line[:110]); y -= 14
        if y < 60: c.showPage(); c.setFont("DJ", 10); y = 800
    c.save()


if SRC.exists(): shutil.rmtree(SRC)
rows = []
for r in RECORDS:
    ext = {"pdf": "pdf", "txt": "txt", "none": "pdf"}[r["fmt"]]
    rel = Path(r["source"].lower()) / r["folder"] / f"{r['id']}.{ext}"
    r["path"] = rel.as_posix()
    (SRC / rel).parent.mkdir(parents=True, exist_ok=True)
    if r["fmt"] == "pdf": write_pdf(SRC / rel, r["body"])
    elif r["fmt"] == "txt": (SRC / rel).write_text(r["body"], encoding="utf-8")
    else: write_pdf(SRC / rel, "[scanned image placeholder - OCR not yet run]")
    rows.append(r)

cols = ["id", "source", "path", "title_en", "title_ar", "doc_type", "dept", "date", "status", "version", "series", "supersedes", "lang", "access", "allowed_roles",
        "partner", "followup", "conflict_group", "scanned", "notes", "topic"]
with open(DATA / "manifest.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
(DATA / "partners.json").write_text(json.dumps({k: {"en": v[0], "ar": v[1]} for k, v in PARTNERS.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
(DATA / "departments.json").write_text(json.dumps({k: {"en": v[0], "ar": v[1]} for k, v in DEPTS.items()}, ensure_ascii=False, indent=1), encoding="utf-8")

# ---------------------------------------------------------------- users and filing guide (OUR OWN, not CAVT's official guide)
users = {
    "guest": {"name": "Guest (public records only)", "roles": ["public"]},
    "staff": {"name": "General staff", "roles": ["public", "internal"]},
    "procurement": {"name": "Procurement officer", "roles": ["public", "internal", "procurement"]},
    "hr": {"name": "HR manager", "roles": ["public", "internal", "hr"]},
    "reviewer": {"name": "Documentation reviewer", "roles": ["public", "internal", "reviewer"]},
}
# DUMMY demo accounts: staff ID + password "demo-<account>". Only salted hashes are stored.
import sys; sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.auth import hash_password
ROLE_TEXT = {"guest": ["Guest", "A visitor with no staff access. Can only read public information such as courses, admission requirements, contact details and opening hours."], "staff": ["General staff", "A regular CAVT employee. Can search and read internal records, and suggest where a new document should be filed."], "procurement": ["Procurement officer", "The person who handles buying equipment and services for CAVT, including tenders (formal bidding for large purchases). Also opens restricted procurement records such as tender scores."], "hr": ["HR manager", "The person responsible for staff matters: leave, salaries and disciplinary cases. Also opens restricted HR records."], "reviewer": ["Documentation reviewer", "The person who checks filing suggestions and approves, changes or rejects them before anything is filed. Also reads the audit log (who searched or opened what)."]}
for i, (k, v) in enumerate(users.items()):
    v["title"], v["what"] = ROLE_TEXT[k]
    v["staff_id"] = f"CAVT-{1000 + i}"; v["password_hash"] = hash_password("demo-" + k)
(DATA / "users.json").write_text(json.dumps(users, indent=1), encoding="utf-8")

guide = {"_note": "TEAM-WRITTEN synthetic filing guide. CAVT's official documentation classification guide has not been supplied; replace this file when it is.",
         "categories": [
    {"id": "POL", "name_en": "Policies and procedures", "name_ar": "السياسات والإجراءات", "owner_dept": "QA", "folder": "{dept}/Policies", "tags": ["policy", "procedure"], "keywords_en": ["policy", "procedure", "guideline", "regulation"], "keywords_ar": ["سياسة", "إجراء", "دليل", "لائحة"]},
    {"id": "TRP", "name_en": "Training reports", "name_ar": "تقارير التدريب", "owner_dept": "TRN", "folder": "Training_Affairs/Reports", "tags": ["training", "report"], "keywords_en": ["training", "report", "attendance", "completion", "program"], "keywords_ar": ["تدريب", "تقرير", "حضور", "إنجاز", "برنامج"]},
    {"id": "PAR", "name_en": "Partner agreements and correspondence", "name_ar": "اتفاقيات ومراسلات الشركاء", "owner_dept": "PAR", "folder": "DIWAN/Partners", "tags": ["partner", "agreement"], "keywords_en": ["partner", "agreement", "memorandum", "mou", "cooperation"], "keywords_ar": ["شريك", "اتفاقية", "مذكرة", "تعاون"]},
    {"id": "MIN", "name_en": "Meeting minutes", "name_ar": "محاضر الاجتماعات", "owner_dept": "REC", "folder": "{dept}/Minutes", "tags": ["minutes", "meeting"], "keywords_en": ["minutes", "meeting", "decisions", "agenda"], "keywords_ar": ["محضر", "اجتماع", "قرارات"]},
    {"id": "FIN", "name_en": "Finance and budget", "name_ar": "المالية والموازنة", "owner_dept": "FIN", "folder": "Finance/Budget", "tags": ["finance", "budget"], "keywords_en": ["budget", "invoice", "expenditure", "finance", "payment"], "keywords_ar": ["موازنة", "فاتورة", "إنفاق", "مالي", "دفع"]},
    {"id": "PRC", "name_en": "Procurement and tenders", "name_ar": "المشتريات والعطاءات", "owner_dept": "PRC", "folder": "Procurement/Tenders", "tags": ["procurement", "tender"], "keywords_en": ["tender", "bid", "quotation", "purchase", "supplier", "vendor"], "keywords_ar": ["عطاء", "عرض", "شراء", "مورد"]},
    {"id": "HRR", "name_en": "Human resources (restricted)", "name_ar": "الموارد البشرية (مقيد)", "owner_dept": "HR", "folder": "Human_Resources/Restricted", "tags": ["hr", "restricted"], "keywords_en": ["salary", "disciplinary", "employee", "leave", "recruitment"], "keywords_ar": ["راتب", "انضباط", "موظف", "إجازة", "تعيين"]},
    {"id": "OPS", "name_en": "Facilities and maintenance", "name_ar": "المرافق والصيانة", "owner_dept": "OPS", "folder": "Operations_and_Facilities/Maintenance", "tags": ["facilities", "maintenance"], "keywords_en": ["maintenance", "equipment", "inspection", "workshop", "repair"], "keywords_ar": ["صيانة", "معدات", "فحص", "ورشة", "إصلاح"]},
    {"id": "CIR", "name_en": "Circulars and notices", "name_ar": "التعاميم والإشعارات", "owner_dept": "REC", "folder": "{dept}/Circulars", "tags": ["circular", "notice"], "keywords_en": ["circular", "notice", "announcement", "reminder"], "keywords_ar": ["تعميم", "إشعار", "إعلان", "تذكير"]},
]}
(DATA / "filing_guide.json").write_text(json.dumps(guide, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(rows)} records written to {SRC}")
