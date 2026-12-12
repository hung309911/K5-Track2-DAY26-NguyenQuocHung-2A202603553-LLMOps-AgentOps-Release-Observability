# Day26 · Release gate cho trợ lý vận hành LogiX-VN

**Nguyễn Quốc Hùng · 2A202603553 · K5 Track 2**

Trên cùng 20 ticket, v2 phân loại đúng mức ưu tiên của 18 ticket, tăng 6 so với v1. Khi tăng `temperature` lên 1,3, hotfix làm hỏng hai JSON và bỏ sót một ca chuyển cấp VIP. Sau diễn tập, [registry](../../release/registry.json) và Langfuse cùng trỏ về **v2**. [Đối chiếu 270 trace và 6 quyết định gate](../../submission/evidence/verification.txt).

## 1. Thông tin và cách đối chiếu

| Mục | Giá trị |
|---|---|
| Học viên | Nguyễn Quốc Hùng · `2A202603553` theo [student.yaml](../../student.yaml) |
| Email dùng cho commit | `297899997+hung309911@users.noreply.github.com` (địa chỉ ẩn email của GitHub) |
| Repository | [hung309911/K5-Track2-DAY26-NguyenQuocHung-2A202603553-LLMOps-AgentOps-Release-Observability](https://github.com/hung309911/K5-Track2-DAY26-NguyenQuocHung-2A202603553-LLMOps-AgentOps-Release-Observability) · private |
| Môi trường | Windows x64, Python 3.12.16, google-adk 2.16.1, Langfuse SDK 4.18.0, Langfuse OSS 4.97.0 trong Docker |
| Dữ liệu | `ds-b05faaa0dc` cho main, `ds-ccdcde6e16` cho peak. Mỗi lượt đầy đủ dùng 20 ticket. |
| Bằng chứng | [Ảnh và log](../../submission/evidence/) · [JSON do CLI sinh](../../submission/reports/) · [Audit](../../release/audit_log.jsonl) |

MSSV cố định hạt giống để [chọn ticket](../../src/lab/data.py) và [tạo hotfix](../../src/lab/faults.py). Mock LLM dùng cùng chuỗi số giả ngẫu nhiên theo ID ticket và loại phép thử. Nhờ vậy, đổi bundle rồi chấm lại trên cùng mẫu cho phép so sánh từng câu trả lời. ID lần chạy, thời điểm và trace ID vẫn thay đổi khi chạy lại. Các con số latency và cost dưới đây do mock mô phỏng. Thời gian thực hiện lệnh rollback được đo riêng.

## 2. CP1 · Theo dõi agent Google ADK

Lần chạy thành công dùng `GEMINI_MODEL=gemini-3.1-flash-lite`. [Log của bốn ví dụ](../../submission/evidence/cp1-gemini-3.1-flash-lite.txt) và [mã ADK](../../src/part1_adk_tracing.py) cho phép đối chiếu các bước sau.

| Ví dụ | Trace ID và ảnh Langfuse | Dấu hiệu cần kiểm tra |
|---|---|---|
| 1 · Hello | [`0664d5d56014458bf146aa4f2650e531`](../../submission/evidence/cp1-trace-example1.png) | Hai lượt `call_llm` bao quanh `say_hello`. Lời chào trả về là “Hello Langfuse 👋”. |
| 2 · Truy vấn theo tên | [`eb895cfc70f7f80bb7536252388922bc`](../../submission/evidence/cp1-trace-named.png) | `hello-agent-request` có tag `google-adk`, `cookbook` và metadata `example=named-trace`. |
| 3 · Pipeline | [`28568de70130075c2069d580bbd2c6e4`](../../submission/evidence/cp1-trace-pipeline.png) | `researcher` dùng 74 token, `writer` dùng 155. Hai ý về quan sát ứng dụng LLM và công cụ đánh giá được truyền qua `research_notes`, rồi [tóm tắt thành một câu](../../submission/evidence/cp1-writer.png). |
| 4 · Phản hồi | [`d3f236d2030080e4c46ae70cdf2d71f1`](../../submission/evidence/cp1-trace-score.png) | Span gốc `adk-request` dùng ID tạo trước. `create_score` dùng lại ID này cho `user-feedback`, kiểu NUMERIC, giá trị 1 và [comment “The answer was helpful.”](../../submission/evidence/cp1-score-comment.png). |

**Vì sao dùng `run_async()`?** `propagate_attributes` đặt thuộc tính trên context OpenTelemetry hiện hành. Vòng `async for` của ví dụ 2 giữ context đó trong phạm vi `with` khi agent, model và tool mở span. `run()` đồng bộ chuyển việc chạy sang thread và event loop riêng, nên việc truyền thuộc tính phụ thuộc vào cách SDK sao chép context. ADK 2.16.1 có gọi `copy_context()` trong `Runner.run`. Dùng trực tiếp `run_async()` tránh phụ thuộc chi tiết này. Ảnh ví dụ 2 cho thấy tên, tag và metadata cùng nằm trên trace có tool.

## 3. CP2 · Bundle bất biến và điểm yếu của v1

[Bundle v1](../../release/bundles/v1.yaml) có digest **`sha256:417e8368e80dc27a`**. [Bộ lọc version](../../submission/evidence/cp2-langfuse-filter-v1.png) chọn `v1-417e8368` cho nhiều lần chạy. Riêng [baseline đầy đủ](../../submission/reports/eval-v1-417e8368.json) có [session `eval-main-24297b91`](../../submission/evidence/cp2-v1-metadata.png). Dùng thêm session để tránh gộp lượt chấm thiếu hoặc lượt chỉ có 10 ticket.

[Hàm tính digest](../../src/lab/bundle.py) chọn các trường hiện diện trong `model`, `params`, `prompt`, `tools`. Chúng quyết định hành vi, kể cả tên đối số lồng trong schema. JSON chuẩn hóa sắp thứ tự khóa đệ quy, giữ thứ tự phần tử mảng và mã hóa UTF-8 trước khi lấy 16 ký tự hex đầu của SHA-256. `name`, `description`, `commit_message` chỉ mô tả bản phát hành. Sửa lời mô tả giữ nguyên digest.

Trong [thử nghiệm trên bản sao tạm](../../submission/evidence/cp2-immutability.txt), đổi riêng temperature 0,2 → 0,3 làm digest thành `sha256:f749318531a3be89`. Lệnh eval dừng với exit 1 trước khi chấm. Nếu một version có thể trỏ tới hai cấu hình, việc gắn lại nhãn cũ sẽ không bảo đảm khôi phục được hành vi trước sự cố.

**Priority yếu nhất** với 12/20 đúng. Category đúng 20/20 và escalate đúng 15/20. Điểm tổng là 47/60 trường, tức 78,33%. Cả 20 JSON hợp lệ, có 0 lỗi trên 11 lượt cần tra cứu. P95 là 1.049 ms và chi phí bình quân 0,000064 USD.

| Ticket và nhãn chuẩn trong [dữ liệu](../../data/tickets.jsonl) | Kết quả v1 | Kết quả v2 của lần promote |
|---|---|---|
| T003 · VIP trễ 5 ngày, P1 và chuyển cấp | [`c9618d98be929cce12851202dc81f365`](../../submission/evidence/cp2-v1-T003.png) · P3, true | [`19330c41c34243fb3bc193a29b58c1cb`](../../submission/evidence/cp4-v2-T003.png) · P1, true |
| T033 · Điện thoại hỏng của khách VIP, P1 và chuyển cấp | [`5560ae2eed4c6f8ff09f3e71b4d4ef54`](../../submission/evidence/cp2-v1-T033.png) · P3, false | [`aadc3937adabe5a5cf993b860b372fff`](../../submission/evidence/cp4-v2-T033.png) · P1, true |
| T019 · Hàng hỏng trị giá 11,5 triệu đồng, P1 và chuyển cấp | [`a3cdec8caaf33e9b5a26a077d08f6fff`](../../submission/evidence/cp2-v1-T019.png) · P2, false | [`f23a35fcfe248ddae50633770a680e41`](../../submission/evidence/cp4-v2-T019.png) · P2, true |

T019 cho thấy giới hạn của v2. Agent đã chuyển cấp đúng nhưng vẫn hạ mức ưu tiên. Cần theo dõi cả ba trường và kiểm tra tính nhất quán giữa P1 và escalate.

## 4. CP3 · Eval gate

[Gate](../../src/lab/gate.py) kiểm bằng chứng ở cả hai phía trước khi áp dụng năm check trong [gate-v1](../../release/policy.yaml). Các lệnh dưới đây chạy từ thư mục gốc với cùng baseline.

```powershell
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-temperature.json
```

1. [Lượt giới hạn 10 ticket](../../submission/evidence/cp3-limit.txt) được chấm đủ 10/10, score 76,67%. Tuy nhiên `n=10` thấp hơn 15 nên [INCONCLUSIVE, exit 2](../../submission/evidence/cp3-gate-inconclusive.txt). Chênh lệch điểm mới 1,67 điểm phần trăm dễ tạo cảm giác an toàn. Phải lấy đủ mẫu trước khi kết luận.
2. [Bundle thử](../../scratch/v1-temp.yaml) chỉ tăng temperature lên 1,2. [Đủ 20 ticket](../../submission/evidence/cp3-temp.txt), JSON chạm đúng ngưỡng 95%, lỗi tool 0%, tỉ lệ p95 và chi phí cùng bằng 1. Score còn 55%, giảm 23,33 điểm phần trăm so với mức cho phép 2. Kết quả [FAIL, exit 1](../../submission/evidence/cp3-gate-scratch.txt) chỉ ra check cần sửa là `score_drop`.

INCONCLUSIVE yêu cầu bổ sung dữ liệu. FAIL có đủ dữ liệu để bác bỏ candidate theo policy. Cả hai đều dừng phát hành bình thường. Ở lần thứ hai, nếu chỉ dùng hai ngưỡng tuyệt đối, bản giảm 14/60 trường đúng vẫn lọt. [Test biên](../../tests/test_my_release.py) còn kiểm tra trường hợp 98% → 95% vẫn phải FAIL vì mức giảm là 3 điểm phần trăm.

## 5. CP4 · V2 và quyết định phát hành

[V2](../../release/bundles/v2.yaml) có digest `sha256:7cd5bb049ae2bbfb`. V1 chỉ liệt kê các mức ưu tiên. V2 xét thiệt hại và thời gian trễ, tách ca VIP, hàng hỏng giá trị cao khỏi yêu cầu thông tin, đồng thời viết rõ khi nào chuyển cấp. Ví dụ VIP trễ 5 ngày giúp làm rõ ranh giới P1/P2. Vẫn dùng `logix-mini`, temperature 0,2, max_tokens 256 và `lookup_order(order_id)`.

So sánh cặp [baseline](../../submission/reports/rel-adcce1e221-baseline.json) và [candidate](../../submission/reports/rel-adcce1e221-candidate.json) của cùng lần phát hành. Xem T003, T033 và T019 ở mục 3 để đối chiếu từng ticket.

| Metric | v1 | v2 | Thay đổi |
|---|---:|---:|---:|
| Score | 78,33% | 96,67% | +18,33 điểm % |
| Category | 20/20 | 20/20 | 0 |
| Priority | 12/20 | 18/20 | +6 |
| Escalate | 15/20 | 20/20 | +5 |
| JSON hợp lệ | 100% | 100% | 0 |
| Lỗi tool | 0/11 | 0/11 | 0 |
| P95 mô phỏng | 1.049,0 ms | 1.084,6 ms | +35,6 ms |
| Chi phí mô phỏng/ticket | 0,000064 USD | 0,000078 USD | +0,000014 USD |

Prompt dài hơn làm tăng chi phí đầu vào. [Gate](../../submission/reports/rel-adcce1e221-gate.json) đo tỉ lệ p95 là 1,03394 so với trần 1,30. Chi phí tăng 21,875%, tỉ lệ 1,21875 so với trần 2,0. So với v1, v2 xử lý đúng thêm 11 trường trên 60. Hai mức ưu tiên còn sai thuộc T019 và T060.

| Lần phát hành | Kết quả và lý do | Nhãn sau xử lý |
|---|---|---|
| [`rel-b8d4bcb79e`](../../submission/evidence/cp4-pause.txt) · `--judge-timeout 0.3` | [INCONCLUSIVE](../../submission/reports/rel-b8d4bcb79e-gate.json) · Mỗi bên chỉ chấm 11/20, tức 55% so với yêu cầu 90%. Điểm 100% của candidate chỉ mô tả 11 ticket đó. | `paused` · v1 |
| [`rel-adcce1e221`](../../submission/evidence/cp4-promote.txt) · chấm lại đầy đủ | PASS · 20/20 mỗi bên, đạt cả 5 check. Digest giữ nguyên nên registry dùng lại v2. | `promoted` · v2 |

[PR #1](https://github.com/hung309911/K5-Track2-DAY26-NguyenQuocHung-2A202603553-LLMOps-AgentOps-Release-Observability/pull/1) đã merge sau khi [eval-gate thành công](https://github.com/hung309911/K5-Track2-DAY26-NguyenQuocHung-2A202603553-LLMOps-AgentOps-Release-Observability/actions/runs/48977304267/job/150641625618). [Ảnh kết quả GitHub CLI](../../submission/evidence/cp4-pr-green.png) và [trích log Actions](../../submission/evidence/cp4-pr-green.txt) ghi nhận 37 test qua, baseline là v1.

## 6. CP5 · Sự cố INC-263553

### Diễn biến ngày 12/12/2026

Giờ dưới đây là GMT+7, quy đổi từ UTC của [audit log](../../release/audit_log.jsonl). Khi một lệnh tạo report, dùng thời điểm ghi report. Đây là diễn tập trên dữ liệu giả lập.

| Giờ | Sự kiện | Bằng chứng |
|---|---|---|
| 20:03:51 | Tạo hotfix từ production v2 | [make-fault](../../submission/evidence/cp5-make.txt) · digest `sha256:7dc823021a30c894` |
| 20:04:07 | Mở [PR #2](https://github.com/hung309911/K5-Track2-DAY26-NguyenQuocHung-2A202603553-LLMOps-AgentOps-Release-Observability/pull/2), workflow trả FAIL | [Job GitHub Actions](https://github.com/hung309911/K5-Track2-DAY26-NguyenQuocHung-2A202603553-LLMOps-AgentOps-Release-Observability/actions/runs/48977576073/job/150642496259) · [ảnh GitHub CLI](../../submission/evidence/cp5-pr-red.png) · [log](../../submission/evidence/cp5-pr-red.txt) |
| 20:04:24 | Chặn hotfix, production giữ v2 | [`rel-734f39f654` · blocked](../../submission/evidence/cp5-blocked.txt) |
| 20:04:53 | Override có ticket, production sang v3. Gate vẫn ghi FAIL. | [`rel-6b7f5bd015` · override-promoted](../../submission/evidence/cp5-override.txt) |
| 20:04:57 | [Eval production](../../submission/reports/eval-v3-hotfix-7dc82302.json) xác nhận score 66,67%, JSON 90% | [T033 · `6d9007db7b8154212dfc34570600c20e`](../../submission/evidence/cp5-production-T033.png) · P3, false |
| 20:04:58 | Dời nhãn về v2 | [`rel-f17d5d63f0` · rolled-back](../../submission/evidence/cp5-rollback.txt) |
| 20:05:02 | [Eval sau rollback](../../submission/reports/eval-v2-recovery.json) xác nhận score 96,67%, JSON 100% | [T033 · `370d96588f4e4ee904d7e352f2c6b9e0`](../../submission/evidence/cp5-recovery-T033.png) · P1, true |

### Nguyên nhân và tác động

[Diff với v2](../../submission/evidence/cp5-diff.txt) chỉ ra đúng một thay đổi hành vi, `params.temperature` từ 0,2 lên 1,3. [Metadata của T026](../../submission/evidence/cp5-hotfix-params.png) xác nhận 1,3 và max_tokens vẫn là 256. Trong [mock LLM](../../src/lab/mock_llm.py), thay đổi này làm tăng mức phạt phân loại từ 0 lên 0,20 và xác suất làm hỏng JSON từ 0,01 lên 0,19. Đây là tham số mô phỏng. Tỉ lệ JSON hỏng quan sát được là 2/20.

Khi [lọc `cand-7dc82302`](../../submission/evidence/cp5-filter-candidate.png), chọn session `candidate-a32bf896` của [lần bị chặn](../../submission/reports/rel-734f39f654-candidate.json). Đối chiếu với [v2 cùng lượt](../../submission/reports/rel-734f39f654-baseline.json) cho thấy hai dạng lỗi.

| Ticket | Trace hotfix | Biểu hiện |
|---|---|---|
| T026 | [`fbbeaf6371e55b40df07669de63f592b`](../../submission/evidence/cp5-hotfix-T026.png) | Thiếu dấu nháy mở trước P2. `finish_reason=stop`, cả ba trường bị chấm sai. |
| T030 | [`a4b39f69953bc3527c29ecaf051604d3`](../../submission/evidence/cp5-hotfix-T030.png) | Thiếu dấu nháy mở trước P1, cũng kết thúc bằng `stop`. Nội dung còn chuyển từ hàng hỏng sang hoàn tiền. |
| T033 | [`c9adc8653774d38784f6c1f6f89f5384`](../../submission/evidence/cp5-hotfix-T033.png) | JSON hợp lệ nhưng ticket VIP hỏng điện thoại bị hạ thành P3, false. [V2 · `b2d04d6829961c44669c9ed32386b55b`](../../submission/evidence/cp5-v2-T033.png) trả P1, true. |

Cả hai JSON lỗi đều kết thúc bình thường, nên không có dấu hiệu cắt vì hết token. Lỗi tool vẫn bằng 0/11. So với v2, category giảm từ 20 xuống 16 câu đúng, priority từ 18 xuống 10 và escalate từ 20 xuống 14. Số trường đúng giảm từ 58 xuống 40. Hai JSON hỏng giải thích 6 trường sai, còn lại là các sai lệch ngay cả khi parse được.

**Chỉ dùng ngưỡng tuyệt đối có bắt được sự cố này không?** Có. [Gate của hotfix](../../submission/reports/rel-734f39f654-gate.json) ghi `json_valid_rate=0.90`, dưới 0,95. `score_drop=0.30` cũng vượt 0,02. Hai tỉ lệ p95 và chi phí đều là 1,0. Với bản thử ở CP3, chỉ ngưỡng tuyệt đối sẽ bỏ lọt lỗi vì JSON vẫn đạt 95%. Vì vậy cần duy trì hai loại check.

### Override, rollback và phòng ngừa

Lần override dùng `emergency-promotion-v1`, ticket `INC-263553` và lý do ghi nguyên văn trong [lịch sử nhãn](../../release/registry.json) là “Diễn tập yêu cầu gấp từ Sales, chỉ chạy 20 ticket giả lập để đo tác động rồi hoàn nguyên về v2”. Khi áp dụng thực tế, cần có người duyệt độc lập, thời hạn tự hết hiệu lực, giới hạn traffic và phiên bản đích để khôi phục. Không nên cho qua lỗi phá cấu trúc JSON nếu bên nhận không có đường xử lý dự phòng.

```powershell
python src/run.py rollback --to-version 2 --reason "JSON hợp lệ chỉ còn 90%, score giảm 30 điểm phần trăm và bỏ sót chuyển cấp T033" --ticket INC-263553
```

Lệnh mất **1,173 giây** tính cả khởi động CLI và đồng bộ nhãn. Hai dòng audit override và rollback cách nhau khoảng **5 giây**. Hai đại lượng đo hai khoảng khác nhau. Registry đã có v2 và digest gốc, nên chỉ cần đổi con trỏ `production` và ghi audit. Triển khai lại code còn phải build, phân phối và khởi động bản cũ. [Trạng thái cuối](../../submission/evidence/cp5-status.txt) xác nhận chuỗi nhãn v1 → v2 → v3 → v2.

Để phòng ngừa, tách cấu hình sinh summary khỏi cấu hình phân loại, yêu cầu review khi tăng temperature và bổ sung kiểm tra VIP bị hạ cấp như T033. PR #2 đã đóng, chưa merge. [File v3](../../release/bundles/v3-hotfix.yaml) trên `main` là bản do CLI tạo lại để đối chiếu registry và tái hiện lỗi. GitHub trả [403 khi kiểm tra bảo vệ nhánh](../../submission/evidence/branch-protection.txt) trên repo private này. Workflow báo đỏ và quy trình lab chặn promote. Việc từ chối merge PR đỏ ở đây do người vận hành thực hiện.

## 7. Bonus

### B1 · Canary theo session

[StickyRouter](../../src/lab/canary.py) lưu lựa chọn ngay lần đầu. [Lần thử với session `7`](../../submission/evidence/verification.txt) cho bucket 7. Với tỉ lệ 5%, session đi stable. Khi tăng lên 25%, điều kiện `7 < 25` trở thành đúng dù hash giữ nguyên. Nếu tính lại mỗi lượt, cùng một cuộc hội thoại sẽ đổi bundle. Router giữ stable qua 25%, 50%, 100% và chỉ gán canary khi session cũ đã kết thúc.

[Ba test](../../tests/test_my_canary.py) kiểm tra tăng tỉ lệ giữa chừng, điều kiện bằng ngưỡng và abort. Khi abort, danh sách cần drain là `T1`, `T9` theo thứ tự, vì `T2` đã đóng. Session mới về stable, còn session canary đang mở tiếp tục với cấu hình cũ đến khi đóng.

### B2 · Thay đổi cơ cấu đầu vào

[Log drift](../../submission/evidence/b2-drift.txt) cho **PSI = 0,4442**, vượt 0,2. Lệnh này so 20 ticket main của học viên với toàn bộ 40 ticket peak. Tỉ trọng hàng hỏng giảm từ 25% xuống 5%, riêng nhóm này đóng góp khoảng 0,322 vào PSI. Tỉ trọng giao trễ tăng từ 40% lên 57,5%.

| V2, cùng digest | [Main sau rollback](../../submission/reports/eval-v2-recovery.json) | [Peak](../../submission/reports/eval-v2-peak.json) |
|---|---:|---:|
| Mẫu được chấm | 20 | 20 |
| Score | 96,67% | 90,00% |
| Category / priority / escalate | 100% / 90% / 100% | 90% / 90% / 90% |
| JSON hợp lệ | 100% | 95% |
| Số ticket cần tra cứu / số lỗi tool | 11 / 0 | 16 / 0 |
| P95 | 1.084,6 ms | 1.119,5 ms |
| USD/ticket | 0,000078 | 0,000078 |

Lệnh eval peak lấy 20 trong 40 ticket, khác phạm vi dùng để tính PSI. [P012 · `9fffd5111e7bea579453cac9c477b85c`](../../submission/evidence/b2-peak-P012.png) hỏng JSON, mất cả ba trường. Mức giảm điểm xảy ra khi bundle không đổi. Các ID và nội dung cũng thay đổi, nên hai mẫu nhỏ này chưa tách được ảnh hưởng riêng của cơ cấu category khỏi độ khó của từng ticket.

Đề xuất theo dõi từ PSI 0,1. Khi PSI trên 0,2 trong hai cửa sổ liên tiếp, mỗi cửa sổ có ít nhất 100 ticket đã gán nhãn, kiểm tra theo nhóm và so với kỳ cùng mùa. Báo trực nếu đồng thời score giảm quá 2 điểm phần trăm hoặc JSON dưới 95%. Với cỡ mẫu hiện tại, ưu tiên xem thêm ticket và theo dõi P012 trước khi quyết định đổi bundle.

## 8. Khó khăn và cách xử lý

- Lúc 19:58:36, [Gemini trả 429](../../submission/evidence/cp1-gemini-3.5-flash.txt) do giới hạn số yêu cầu mỗi phút. Lúc 20:00:29, [Flash Lite trả 503](../../submission/evidence/cp1-gemini-3.5-flash-lite.txt) khi nhu cầu cao. Chuyển sang `gemini-3.1-flash-lite` và yêu cầu gọi hàm ngay cả với “hi”, rồi sao chép đúng kết quả tool. Lúc 20:02:03, lần chạy hoàn tất cả bốn ví dụ. Kiểm tra cây span giúp phát hiện trường hợp model chỉ tự trả lời “Hello!”.
- CLI mặc định đặt tên theo bundle và digest. Nếu dùng chung đường dẫn cho hai lượt v1, lượt 10 ticket sẽ ghi đè baseline. [Lệnh lấy mẫu](../../submission/evidence/cp3-limit.txt) dùng `--out` riêng. Lượt [sau khôi phục](../../submission/evidence/cp5-recovery.txt) và [cao điểm](../../submission/evidence/b2-peak.txt) cũng dùng hai đích khác nhau.
- Trên máy Windows này pytest gặp `WinError 5` ở thư mục tạm mặc định. Chạy `python -m pytest -q --basetemp=.venv/pytest-day26` trong môi trường ảo. Cả hai job GitHub trên Python 3.11 chạy được trực tiếp `pytest -q`.

## 9. Tự đánh giá theo rubric

Ước lượng dựa trên bằng chứng hiện có, chưa có kết quả test ẩn và chưa tính việc nộp LMS.

| Mục | Điểm dự kiến | Căn cứ |
|---|---:|---|
| C1 | 10/10 | Bốn trace thật, có tool, metadata, pipeline và score. |
| C2 | 15/15 | Baseline theo MSSV, thử sai digest và ba cặp trace. |
| C3 | 24/25 | Đã thử hai kết quả gate, dữ liệu thiếu, mẫu sát biên và năm check cùng hỏng. |
| C4 | 19/20 | V2 đạt gate, có đủ hai dòng audit và check xanh. Bằng chứng CI dùng log GitHub CLI và link job. |
| C5 | 19/20 | Tìm lỗi JSON và lỗi nghiệp vụ, kiểm tra lại sau rollback. Check đỏ có link job và log. |
| C6 | 8/10 | Đã có file, ảnh và đối chiếu. Cần bảo đảm quyền đọc repo private khi nộp LMS. |
| Tổng dự kiến | **95/100** | Bonus đánh giá riêng. |
| B1 / B2 | **5/5 + 5/5** | Ba test canary, PSI, số liệu peak và đề xuất cảnh báo. |

Bài học rõ nhất là phải kiểm tra cùng một ticket xuyên suốt vòng phát hành. Với T033, JSON vẫn hợp lệ ở cả v2 và v3, nhưng hotfix đã hạ P1 xuống P3 và bỏ chuyển cấp. Nếu chỉ đếm lỗi cú pháp, đội vận hành sẽ bỏ qua ca VIP này. Bước xác nhận sau rollback cần kiểm tra lại hành vi trên T033 bên cạnh việc đọc nhãn trong registry.

## 10. Tài liệu và công cụ

- [Đề gốc VinUni-AI20k](https://github.com/VinUni-AI20k/K5-Track2-Day26-LLMOps-AgentOps-Release-Observability) cùng [checkpoints](../../CHECKPOINTS.md), [rubric](../../RUBRIC.md), [quy định](../../RULES.md) và mã nguồn mock của lớp.
- [Langfuse Cookbook cho Google ADK](https://colab.research.google.com/github/langfuse/langfuse-docs/blob/main/cookbook/integration_google_adk.ipynb) được dẫn trong file mẫu. Phần giải thích context cũng đối chiếu với `google/adk/runners.py` bản 2.16.1 đã cài.
- [Hướng dẫn Docker Compose của Langfuse](https://langfuse.com/self-hosting/deployment/docker-compose) và [cấu hình tham khảo](https://github.com/langfuse/langfuse/blob/main/docker-compose.yml) dùng để chạy project riêng trên máy. Ảnh Langfuse ghi lại giao diện thật. Hai ảnh PR trình bày dữ liệu lấy từ `gh pr checks` và `gh run view --log`, kèm link gốc.
- **AI đã dùng** gồm OpenAI Codex hỗ trợ triển khai các hàm, viết test, thiết kế prompt v2, chạy CLI và PR, thu thập bằng chứng, đối chiếu số liệu và soạn báo cáo. Gemini thực thi agent ở CP1. Các lượt CP2–CP5 và B2 dùng mock LLM của đề.
