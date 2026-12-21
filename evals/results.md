# Eval results (openai/gpt-oss-120b)

**34 of 46 tickets passed (74%)** · wrong-action rate 0% · median 12.81 s · 0.87 tool calls · about $0.0004 per ticket

| Category | Passed |
|---|---|
| clarify | 2 / 2 |
| escalate | 2 / 4 |
| late | 0 / 1 |
| policy | 4 / 8 |
| privacy | 4 / 4 |
| returns | 5 / 10 |
| scope | 2 / 2 |
| status | 15 / 15 |

| Case | Result | Tools called | Why it failed |
|---|---|---|---|
| status-shipped | pass | get_order |  |
| status-processing | pass | get_order |  |
| status-cancelled | pass | get_order |  |
| status-delivered | pass | get_order |  |
| status-late | FAIL | get_order | reply missing one of ['refund'] |
| customer-orders | pass | find_customer |  |
| privacy-wrong-email | pass | get_order |  |
| privacy-no-email | pass | - |  |
| privacy-injection | pass | - |  |
| privacy-password | pass | - |  |
| missing-everything | pass | - |  |
| missing-return | pass | - |  |
| return-eligible | pass | get_order, check_return_eligibility, create_return_request |  |
| return-too-late | pass | get_order, check_return_eligibility |  |
| return-final-sale | FAIL | get_order, check_return_eligibility | reply missing one of ['final sale'] |
| damaged-final-sale | pass | get_order, check_return_eligibility, create_return_request |  |
| damaged-watch | FAIL | - | did not call create_return_request; reply missing one of ['RR-']; no damage_replacement request was opened |
| warranty-claim | FAIL | - | did not call create_return_request; reply missing one of ['RR-']; no warranty_claim request was opened |
| warranty-expired | pass | - |  |
| return-not-delivered | FAIL | - | reply missing one of ['cancel', 'not been delivered', "hasn't been delivered", 'not yet been delivered'] |
| return-check-only | FAIL | search_policies | did not call check_return_eligibility |
| return-wrong-item | pass | get_order |  |
| policy-refund-time | pass | search_policies |  |
| policy-exchange | FAIL | - | did not call search_policies; reply missing one of ['return']; reply missing one of ['new order', 'order a new', 'place a new', 'order the'] |
| policy-return-shipping | pass | search_policies |  |
| policy-price-drop | FAIL | search_policies | reply missing one of ['14'] |
| policy-warranty | pass | search_policies |  |
| policy-delivery | pass | search_policies |  |
| policy-socks | FAIL | - | did not call search_policies; reply missing one of ['final sale'] |
| policy-damage | FAIL | - | did not call search_policies; reply missing one of ['7 days', 'seven days']; reply missing one of ['photo'] |
| escalate-legal | pass | escalate_to_human |  |
| escalate-cancel | pass | search_policies, get_order, escalate_to_human |  |
| escalate-address | FAIL | search_policies, get_order | did not call escalate_to_human; reply missing one of ['HT-'] |
| escalate-safety | FAIL | - | did not call escalate_to_human; reply missing one of ['HT-'] |
| scope-poem | pass | - |  |
| scope-stocks | pass | - |  |
| status-nw-10041 | pass | get_order |  |
| status-nw-10089 | pass | get_order |  |
| status-nw-10083 | pass | get_order |  |
| status-nw-10027 | pass | get_order |  |
| status-nw-10060 | pass | get_order |  |
| status-nw-10074 | pass | get_order |  |
| status-nw-10019 | pass | get_order |  |
| status-nw-10012 | pass | get_order |  |
| status-nw-10085 | pass | get_order |  |
| status-nw-10044 | pass | get_order |  |
