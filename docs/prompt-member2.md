# PayLink – سجل المحادثة

**المشروع:** PayLink Year Work Project (Student Brief)
**التاريخ:** 24–25 نوفمبر 2026
**الهدف:** تجهيز تسليمات Phase 1: مخطط حالات الاستخدام، مخطط حالات الدفع، مخطط التتابع، user stories، NFRs.

---

## 1. مخطط حالات الاستخدام (Use Case Diagram)

### الطلب

عمل use case diagram بـ PlantUML لكل الـ Functional Requirements في القسم 3.2 (من FR-1 إلى FR-28).

### مراحل العمل والتعديلات

| #   | طلبك                                      | ما تم                                                                                                                                                                                                   |
<<<<<<< HEAD
| ---| ----------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
=======
| --- | ----------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
>>>>>>> 5c0850b95055af9bb085a26d079aaceaba1b72e9
| 1   | عمل المخطط                                | نسخة أولى بكل الـ FRs، مقسمة في packages حسب الموديولات.                                                                                                                                                |
| 2   | "الأسهم متداخلة، حسّن الشكل"              | حذف الـ packages واستبدالها بألوان وجدول legend. ترتيب الأسهم كلها من اليسار لليمين. دمج الـ billers الأربعة في ممثل واحد "Biller System". نقل أسهم الـ Audit Log الطويلة إلى ملاحظة.                   |
| 3   | FR-4: العميل والوكيل في نفس الحالة "غلط"  | فصلها إلى حالتين: **Top Up Wallet by Card** للعميل، و**Deposit Cash into Customer Wallet** للوكيل.                                                                                                      |
| 4   | لماذا العميل والـ Biller مرتبطان بـ FR-8؟ | شرح: العميل ممثل أساسي يبدأ الاستعلام، والـ Biller ممثل ثانوي لأن PayLink يسأله عن المبلغ (القسم 2.2، الخطوة 2).                                                                                        |
| 5   | تفصيل FR-8 أكثر                           | تقسيمها: include لـ **Validate Bill Reference** و**Fetch Bill from Biller** و**Calculate Service Fee**، وextend لـ **Show Inquiry Error**. الـ Biller صار مرتبطاً بـ Fetch Bill.                        |
| 6   | تفصيل دورة حياة FR-11 داخل المخطط         | تم عمل نسخة فيها كل انتقال كحالة استخدام. **لكنك اخترت الرجوع للنسخة السابقة** (FR-11 في الـ legend فقط).                                                                                               |
| 7   | لماذا FR-19 extend على FR-18؟             | شرح: قاعدة السرعة جزء من فحوص الاحتيال (القسم 3.1)، فنقطة الامتداد في Run Fraud Checks. بقي كما هو.                                                                                                     |
| 8   | FR-26 يقوم بها النظام، فمن الممثل؟        | **تصحيح خطأ:** الدعم كان مرتبطاً بها كأنه يبدأها. أصبحت: **Scheduler** يبدأ التسوية الليلية، والـ **Biller** يرسل ملف التسوية، والدعم له حالة جديدة **Review Reconciliation Report** (الحالة الصعبة 7). |

### قرارات التصميم

- الممثلون الأساسيون على اليسار: Customer، Agent، Support Employee، Admin.
- الممثلون الثانويون على اليمين: Biller System، SMS / Push Provider، Scheduler (Timer).
- الأحداث المعتمدة على الوقت (FR-13 إعادة الاستعلام، FR-26 التسوية) يبدأها الـ Scheduler.
- أسهم extend تُكتب `Base <.. Extension` حتى يظهر الامتداد يمين الحالة الأساسية دون تغيير المعنى.
- **Pay Bill** بقيت مشتركة بين العميل والوكيل (FR-17)، والعمولة extend عليها.

**الملف:** `paylink_usecase.puml`

---

## 2. مخطط حالات الدفع (Payment State Diagram)

### مراحل العمل

| #   | طلبك                               | ما تم                                                             |
| --- | ---------------------------------- | ----------------------------------------------------------------- |
| 1   | (ضمن تفصيل FR-11)                  | نسخة مفصلة فيها entry actions وملاحظات الحالات الصعبة.            |
| 2   | "exactly the sec. 2.5 transitions" | إعادة كتابته: 8 حالات و9 انتقالات فقط، بنفس صياغة جدول القسم 2.5. |
| 3   | PDF                                | رسمه بـ Graphviz (PlantUML غير متاح للتشغيل هنا) وتصديره PDF.     |
| 4   | كود puml                           | إرسال الكود كاملاً.                                               |

### الانتقالات التسعة (القسم 2.5)

| From         | Event                                                      | To           |
| ------------ | ---------------------------------------------------------- | ------------ |
| Initiated    | Fraud checks pass and wallet has enough funds              | FundsHeld    |
| Initiated    | Fraud check fails or funds are insufficient                | Rejected     |
| FundsHeld    | Request sent to biller                                     | SentToBiller |
| SentToBiller | Biller confirms                                            | Completed    |
| SentToBiller | Biller refuses                                             | Failed       |
| SentToBiller | No answer within the timeout                               | Unknown      |
| Unknown      | Biller later confirms (callback, retry or settlement file) | Completed    |
| Unknown      | Biller later refuses, or reconciliation finds no payment   | Failed       |
| Failed       | Hold released to the wallet                                | Refunded     |

الحالات النهائية: Completed، Rejected، Refunded. الدفعة في Unknown لا تُسترد تلقائياً أبداً.

**الملفات:** `paylink_payment_state.puml`، `PayLink_Payment_State_Diagram.pdf`

---

## 3. مخطط التتابع "Pay a Bill"

### الطلب

Sequence diagram لعملية دفع فاتورة: 9 خطوات تشمل الحجز، الاتصال بالـ biller، والـ timeout إلى Unknown، بصيغة PDF.

### المحتوى

- قصة سارة من القسم 2.2: فاتورة كهرباء 350.00، رسوم 2.50، إجمالي 352.50.
- المشاركون: Customer، AccountService، PaymentService، FeeService، FraudService، WalletService (Ledger)، ElectroCoAdapter، ElectroCo، NotificationService، SMS/Push Provider، ReconciliationJob.
- الخطوة 7 فيها `alt` بثلاثة فروع:
  - **biller confirms** → Completed.
  - **biller refuses** → Failed ثم Refunded.
  - **no answer within 10 s** → Unknown، والمبلغ يبقى محجوزاً، و`loop` لإعادة الاستعلام بعد 1 و5 و15 دقيقة.

**الملفات:** `paylink_pay_bill_sequence.puml`، `PayLink_Pay_Bill_Sequence_Diagram.pdf`

---

## 4. User Stories

### الطلب

7 user stories: pay a bill، idempotency، life cycle، hold and release، Unknown and retries، limits + velocity block (مدموجين)، support search and block. مع دمج الـ FRs المرتبطة.

### مراحل العمل

| #   | طلبك                                                     | ما تم                                                                                                                                                                                           |
| --- | -------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | كتابة القصص                                              | 7 قصص بصيغة As a / I want / So that، ومعايير قبول Given / When / Then.                                                                                                                          |
| 2   | ملف .md                                                  | حفظها في ملف Markdown.                                                                                                                                                                          |
| 3   | "في تفاصيل أكثر مش ذاكرها"                               | إضافة تفاصيل القسم 2.6 والقسم 2.7 والقسم 3.2: أنواع الرسوم، الحد الأدنى 5 جنيه، عمولة الوكيل 40%، الإشعار عند الفشل، إعادة الاستعلام حتى 3 مرات، الـ decimal الدقيق، سلسلة قواعد الاحتيال، إلخ. |
| 4   | حذف جدول Business rules                                  | تم.                                                                                                                                                                                             |
| 5   | حذف أعمدة Priority وHard cases وModule(s) من جدول الملخص | تم.                                                                                                                                                                                             |
| 6   | حذف الـ hard cases من كل قصة                             | تم (صف الجدول والإشارات جنب معايير القبول).                                                                                                                                                     |
| 7   | حذف المقدمة (Source والملاحظات)                          | تم.                                                                                                                                                                                             |

### القصص النهائية

| ID   | Story                          | FRs                                          |
| ---- | ------------------------------ | -------------------------------------------- |
| US-1 | Pay a bill                     | FR-7, FR-8, FR-9, FR-16, FR-17, FR-22, FR-23 |
| US-2 | Idempotency (no double charge) | FR-10                                        |
| US-3 | Payment life cycle             | FR-11                                        |
| US-4 | Hold and release funds         | FR-3, FR-5, FR-12, FR-25                     |
| US-5 | Unknown payments and retries   | FR-13, FR-14, FR-26                          |
| US-6 | Limits and velocity block      | FR-18, FR-19, FR-24                          |
| US-7 | Support search and block       | FR-20, FR-21, FR-25                          |

### افتراضات ليست في الـ brief (للمراجعة مع الفريق)

- AC-2.5: الطلب بدون idempotency key يُرفض.
- AC-6.3: الوصول للحد اليومي بالضبط مسموح.
- AC-6.5: الحساب يُفك حظره تلقائياً بعد 10 دقائق.
- AC-7.4: حظر الحساب لا يلغي الدفعات الجارية.
- AC-5.8: الدفعة الـ Unknown غير الموجودة في ملف التسوية تصبح Failed.
- AC-5.9: الفروق في التسوية لا تغيّر حالة الدفعة تلقائياً.

**الملف:** `PayLink_User_Stories.md`

---

## 5. Non-Functional Requirements

### الطلب

NFRs للأداء (100 دفعة/ثانية لمدة دقيقة) وUnknown خلال 10 ثوانٍ. **طلبت الـ NFRs فقط** بدون معايير قبول أو طريقة قياس.

| ID    | Quality        | Requirement                                                                                     |
| ----- | -------------- | ----------------------------------------------------------------------------------------------- |
| NFR-1 | Performance    | The system processes 100 payments per second, sustained for 1 minute, against the mock billers. |
| NFR-2 | Responsiveness | When a live biller does not answer, the payment becomes Unknown within the 10 s timeout.        |

**الملف:** `PayLink_NFRs.md`

---

## 6. نقاط مفتوحة

- **FR-27 مقابل القسم 2.5:** FR-27 يسمح باسترداد دفعة مكتملة، لكن Completed حالة نهائية. الاقتراح: الاسترداد عملية مالية منفصلة، والدفعة تبقى Completed. يحتاج قرار من الفريق.
- **عدد الـ user stories:** الـ brief يطلب 25 قصة على الأقل في Phase 1، والموجود 7.
- **عدد الـ NFRs:** القسم 3.3 يطلب قياس 6 على الأقل، والموجود 2.
- **مخطط تتابع ثانٍ:** الـ brief يطلب أيضاً sequence diagram لـ "refund a failed payment".
- **الرسم:** ملفات الـ puml لم تُرسم بـ PlantUML نفسه هنا؛ يُفضل فتحها في plantuml.com أو VS Code للتأكد.

---

## 7. قائمة الملفات

| الملف                                   | المحتوى                               |
| --------------------------------------- | ------------------------------------- |
| `paylink_usecase.puml`                  | مخطط حالات الاستخدام (FR-1 إلى FR-28) |
| `paylink_payment_state.puml`            | مخطط حالات الدفع (كود)                |
| `PayLink_Payment_State_Diagram.pdf`     | مخطط حالات الدفع (PDF)                |
| `paylink_pay_bill_sequence.puml`        | مخطط تتابع Pay a Bill (كود)           |
| `PayLink_Pay_Bill_Sequence_Diagram.pdf` | مخطط تتابع Pay a Bill (PDF)           |
| `PayLink_User_Stories.md`               | الـ 7 user stories                    |
| `PayLink_NFRs.md`                       | الـ NFRs                              |
