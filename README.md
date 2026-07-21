# Backend Quản Lý Chi Tiêu — Expense Text Parser (Version 1)

Backend Python phân tích **chuỗi text tự do** (gõ tay hoặc voice-to-text đã
được client chuyển thành text) để trích xuất category / số tiền / ghi chú
cho ứng dụng quản lý chi tiêu gia đình.

> Repo này cũng chứa một module **Receipt/OCR Parser** cũ (`app/services/receipt_parser`,
> `app/api` chưa wiring) đang dang dở — module đó **độc lập hoàn toàn** với
> Expense Text Parser mô tả dưới đây và không được import/tái sử dụng bởi nó.
> Không có logic OCR, ảnh, merchant, hay bounding box nào ảnh hưởng tới luồng
> text tự do.

---

## 1. Kiến trúc module

```
app/
├── main.py                          # FastAPI entrypoint (chỉ wiring Expense Text Parser)
├── api/
│   └── expense_text_routes.py       # POST /analyze-text, POST /{id}/feedback
├── core/
│   ├── config.py                    # TẤT CẢ threshold tập trung tại đây
│   └── database.py                  # Async SQLAlchemy engine/session (SQLite dev)
├── domain/
│   ├── enums.py                     # ExpenseCategory, ExpenseTextReviewReason...
│   ├── entities.py                  # ExpenseMoneyCandidate, ExpenseCategoryCandidate
│   └── constants.py                 # CATEGORY_DISPLAY_NAMES, CATEGORY_NOTE_TEMPLATES,
│                                       EXPENSE_TEXT_CATEGORY_WEIGHTS
├── models/
│   ├── expense_text_request.py      # ExpenseTextAnalyzeRequest, FeedbackRequest
│   └── expense_text_response.py     # ExpenseTextAnalyzeResponse, CategoryResult...
├── services/expense_text_parser/
│   ├── text_normalizer.py           # display_text (giữ dấu) + match_key (bỏ dấu)
│   ├── money_parser.py              # k/tr/nghìn/triệu/củ... -> int VND
│   ├── candidate_scorer.py          # tính điểm 1 category theo tier
│   ├── category_classifier.py       # cascade: user_history > phrase > keyword > fuzzy
│   ├── note_extractor.py            # note = text gốc - phần tiền
│   ├── confidence_calculator.py     # overall_confidence
│   ├── review_detector.py           # need_review + review_reasons
│   └── parser_service.py            # orchestration (không phụ thuộc FastAPI)
├── repositories/
│   ├── expense_category_rule_repository.py   # nạp category_rules.json + text_aliases.json 1 lần
│   └── expense_parse_feedback_repository.py  # bảng expense_text_parse_feedback
├── config_data/
│   ├── category_rules.json          # phrases/strong/medium/negative theo 5 category
│   ├── money_patterns.json          # danh sách unit tr/k/đồng + connector words
│   ├── text_aliases.json            # alias phrase bổ sung (alias_match tier)
│   └── typo_correction_rules.json   # sửa từ viết tắt (đc, vs, hqua...)
└── tests/
    ├── test_expense_text_normalizer.py
    ├── test_expense_text_money_parser.py
    ├── test_expense_text_category_classifier.py
    ├── test_expense_text_note_extractor.py
    └── test_expense_text_parser_integration.py   # 20 test case bắt buộc + API test
```

File/thư mục liên quan đến hoá đơn (`app/services/receipt_parser/*`,
`app/repositories/merchant_mapping_repository.py`,
`app/repositories/category_rule_repository.py`,
`app/config_data/merchant_aliases.json`, `ocr_correction_rules.json`,
`total_keywords.json`, `negative_total_keywords.json`,
`app/domain/enums.ReceiptReviewReason`, `CategoryMatchedBy`,
`MerchantMatchedBy`, `app/domain/constants.CATEGORY_MERCHANT_NOTE_PREFIX`,
`app/domain/constants.CATEGORY_WEIGHTS`) **không được dùng** bởi Expense
Text Parser — đây là phần đã tồn tại từ trước, giữ nguyên nhưng tách biệt.

---

## 2. Request / Response mẫu

`POST /api/v1/expenses/analyze-text`

```json
{
  "request_id": "01J...",
  "user_id": "123",
  "text": "chuyển tiền ăn 100k",
  "locale": "vi-VN",
  "client_platform": "ios",
  "client_version": "1.0.0"
}
```

```json
{
  "request_id": "01J...",
  "category": {
    "code": "food",
    "name": "Ăn uống",
    "confidence": 0.9567,
    "matched_keywords": ["tiền ăn", "chuyển tiền ăn", "ăn"],
    "matched_by": "exact_phrase"
  },
  "amount": {
    "value": 100000,
    "currency": "VND",
    "confidence": 0.97,
    "source_text": "100k"
  },
  "note": { "value": "Chuyển tiền ăn", "confidence": 0.95 },
  "normalized_text": "chuyen tien an 100k",
  "overall_confidence": 0.9617,
  "need_review": false,
  "review_reasons": [],
  "processing_time_ms": 0.12
}
```

`POST /api/v1/expenses/{request_id}/feedback`

```json
{ "final_category": "food", "final_amount": 100000, "final_note": "Chuyển tiền ăn" }
```

---

## 3. Quyết định thiết kế quan trọng

### 3.1 Nhiều số tiền trong 1 câu (section 10.3)

Đã chọn phương án **thống nhất**:

- Nếu tìm được **> 1** candidate tiền có đơn vị hợp lệ:
  - Nếu câu có từ nối `"và"`, `"với"`, `"+"` → **cộng tổng** các candidate,
    `need_review = true`, reason = `multiple_amounts_found`.
  - Nếu không có từ nối → lấy candidate confidence cao nhất,
    `need_review = true`, reason = `amount_ambiguous`.
- Không bao giờ trả `amount = null` khi có candidate hợp lệ — luôn có một
  giá trị "tốt nhất", chỉ đánh dấu review để người dùng xác nhận.

### 3.2a Số thập phân trước đơn vị (đã fix)

`"1.5tr"`, `"2,5tr"`, `"1.25tr"`, `"1.5k"`... nay được nhận đúng
(`1_500_000`, `2_500_000`...). Trước fix, do Tier A/B (số nguyên + đơn vị)
được thử trước, `"1.5tr"` bị khớp nhầm phần `"5tr"` còn sót lại thành
`5_000_000` — một lỗi âm thầm (sai giá trị, không phải không tìm thấy).
Đã thêm 2 tier ưu tiên cao nhất (Tier M/K) xử lý số thập phân trước
tr/triệu và k/nghìn, luôn được thử trước Tier A/B để tiêu thụ trọn vẹn
chuỗi. Xem `test_decimal_amount_before_unit` trong
`test_expense_text_money_parser.py`.

### 3.2 Ưu tiên số có đơn vị tiền (section 10.2)

Regex trích xuất tiền được thiết kế theo 5 tier ưu tiên (triệu/tr/củ >
k/nghìn/ngàn > có ký hiệu đ/đồng/vnd > có dấu phân cách hàng nghìn > số
trần fallback). Số **không có bất kỳ đơn vị/phân cách nào** và độ dài < 4
chữ số (như `"2"` trong `"mua 2 hộp sữa 100k"`) **không bao giờ** trở
thành candidate — không cần loại trừ riêng, đây là hệ quả tự nhiên của
cấu trúc regex.

### 3.3 Category scoring không normalize theo max (khác receipt module)

`EXPENSE_TEXT_CATEGORY_WEIGHTS` dùng **tổng điểm tuyệt đối** (không chia
cho category cao nhất), vì threshold ở section 17.4 (`>=1.0` = cao,
`0.6–1.0` = trung bình, `<0.6` = chưa chắc) giả định thang điểm tuyệt đối.
Điểm được ánh xạ sang confidence qua `score_to_confidence()` trong
`category_classifier.py`.

### 3.4 Token boundary, không phải substring

`ăn` không được match nhầm trong `văn` (sau khi bỏ dấu, `"van"` chứa
substring `"an"`). Mọi phrase/keyword được so khớp bằng cách bọc khoảng
trắng ở cả hai đầu (`contains_token_phrase` trong `candidate_scorer.py`),
đảm bảo chỉ khớp full token, không khớp một phần của từ khác.

---

## 4. Cách chạy local

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

uvicorn app.main:app --reload --port 8000
# Swagger UI: http://localhost:8000/docs
```

Ví dụ gọi thử:

```bash
curl -X POST http://localhost:8000/api/v1/expenses/analyze-text \
  -H "Content-Type: application/json" \
  -d '{"request_id":"demo1","text":"chuyển tiền ăn 100k"}'
```

## 5. Cách chạy test

```bash
source .venv/bin/activate
python -m pytest app/tests/ -v
```

Kết quả hiện tại: **92 passed** (unit test cho normalizer/money
parser/category classifier/note extractor + integration test 20 case bắt
buộc + test qua API bằng `TestClient`).

## 6. Benchmark CCU 20

```bash
python scripts/benchmark_expense_text.py --rounds 15
```

Kết quả đo trên máy dev (M-series Mac, không có network thật — gọi thẳng
vào ASGI app bằng `httpx.ASGITransport`):

```
Total requests: 300 (CCU=20, rounds=15)
Min:    2.22 ms
Mean:   8.09 ms
P50:    4.74 ms
P95:    28.52 ms
P99:    37.19 ms
Max:    51.21 ms
```

P95 ~28ms, dưới mục tiêu 100ms. Số liệu này **chỉ mang tính tham khảo cho
môi trường dev/local** (không network latency thật, dùng SQLite thay vì
MySQL/Postgres production) — cần đo lại trên môi trường staging/production
thật trước khi dùng để cam kết SLA.

## 7. Cách thêm category keyword / phrase mới

1. Mở `app/config_data/category_rules.json`.
2. Thêm phrase/strong_keyword/medium_keyword/negative_phrase vào đúng
   category (5 category cố định: `food`, `home`, `children`, `utilities`,
   `health` — không thêm category mới nếu chưa cập nhật `ExpenseCategory`
   enum trong `app/domain/enums.py`).
3. Muốn thêm alias/synonym riêng (không phải seed gốc) → sửa
   `app/config_data/text_aliases.json` thay vì sửa `category_rules.json`.
4. Không cần sửa code — repository nạp lại JSON mỗi khi app khởi động lại.
5. Restart app (hoặc reload nếu dùng `--reload`) để áp dụng.
6. Chạy `python -m pytest app/tests/test_expense_text_category_classifier.py -v`
   để xác nhận không phá vỡ case cũ.

## 8a. Feedback mining + confidence calibration

```bash
python scripts/feedback_analytics.py --min-count 2
```

Đọc toàn bộ bảng `expense_text_parse_feedback` và in ra:
1. **Calibration report**: chia confidence thành 6 bucket, so với tỷ lệ
   `user_corrected` thực tế trong từng bucket — giúp phát hiện hệ thống
   đang quá tự tin (bucket confidence cao nhưng vẫn bị sửa nhiều).
2. **Gợi ý keyword còn thiếu**: chỉ xét các bản ghi user đổi *category*
   (không phải chỉ sửa amount/note), tách từ trong câu chưa có trong
   `category_rules.json`/`text_aliases.json`, xếp theo tần suất.

Logic tính toán thuần nằm ở
`app/services/expense_text_parser/feedback_insights.py` (có unit test
riêng trong `test_expense_text_feedback_insights.py`, không phụ thuộc
database) — script chỉ là CLI wrapper đọc DB rồi gọi vào đó.

**Quan trọng**: đây là công cụ phân tích dữ liệu thật, không phải nguồn
accuracy giả định. Với vài chục bản ghi demo, số liệu không phản ánh độ
chính xác thực tế — cần đủ lượng feedback thật từ production (khuyến nghị
tool tự cảnh báo khi < 30 bản ghi). Gợi ý keyword cũng **không tự động ghi
vào JSON** — luôn cần người review trước khi thêm để tránh từ đa nghĩa gây
nhầm lẫn (ví dụ "sữa" vừa thuộc `food` vừa thuộc `children`).

## 8. Cách thêm định dạng tiền mới

Sửa `app/config_data/money_patterns.json` (danh sách `million_units`,
`thousand_units`, `currency_suffixes`, `connector_words`). Việc thêm/xoá
alias `"củ"` có thể bật/tắt bằng `million_alias_enabled`.

---

## 9. Giới hạn còn tồn tại của Version 1

- **`user_history`** (ưu tiên #1 trong cascade phân loại category) mới chỉ
  là hook kiến trúc (`classify(..., user_history_category=...)`) — **chưa
  có nguồn dữ liệu thật** (chưa query lịch sử user). Version 1 luôn truyền
  `None`.
- Category có **duy nhất 1 medium_keyword match** (ví dụ "mua nước uống
  50k", "mua nước ngọt 120k", "mua 2 hộp sữa 100k") cho confidence thấp
  (~0.34, dưới threshold review 0.70) dù category được chọn đúng — đây là
  hệ quả của seed data hiện có (các từ này chỉ nằm ở `medium_keywords`,
  không phải `strong_keywords`/`phrases`). Cần bổ sung seed data ở Version 2
  nếu muốn tăng confidence cho các câu chỉ có 1 tín hiệu yếu.
- Fuzzy matching (`fuzz.token_set_ratio`) chạy tuần tự trên tối đa 100
  phrase — đủ nhanh cho seed data hiện tại nhưng chưa có cơ chế prefilter
  theo ký tự đầu/token đầu như module receipt (vì số lượng phrase còn nhỏ).
- Chưa có Alembic migration — bảng `expense_text_parse_feedback` được tạo
  tự động qua `Base.metadata.create_all()` lúc app khởi động (đủ dùng cho
  Version 1/dev, cần thay bằng migration thật trước khi lên production).
- Benchmark mới chạy trên local/dev với SQLite, chưa có số liệu trên môi
  trường production/staging thật với MySQL/Postgres và network latency
  thật.
- Không tuyên bố độ chính xác phân loại tổng thể (accuracy/precision/recall)
  vì **chưa có dataset đánh giá thực tế** ngoài 20 test case trong tài
  liệu thiết kế — các số liệu trong README này chỉ là kết quả benchmark
  hiệu năng (latency), không phải benchmark độ chính xác.

## 10. Đề xuất Version 2

- Kết nối `user_history_category` với dữ liệu category do chính user đó
  từng chọn cho các giao dịch tương tự trước đây (dùng bảng feedback đã
  có `user_corrected=true` làm nguồn).
- Bổ sung seed data cho các phrase "yếu" (nước uống, nước ngọt, sữa...) để
  tăng confidence khi chỉ có 1 tín hiệu.
- Alembic migration thật cho bảng `expense_text_parse_feedback`, chuyển
  `id` sang `BIGINT AUTO_INCREMENT` khi dùng MySQL/Postgres.
- Cân nhắc gộp/so sánh với module Receipt Parser để tái sử dụng chung
  `ExpenseCategory` domain nhưng vẫn giữ pipeline tách biệt.
- Đo benchmark thật trên staging (MySQL/Postgres + network thật, 2 vCPU/
  2-4GB RAM theo đúng mục tiêu hạ tầng) thay vì chỉ benchmark in-process.
