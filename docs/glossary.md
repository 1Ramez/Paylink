# Shared glossary (agree on Day 0; all diagrams must use these names)

| Term | Meaning |
|------|---------|
| Biller | Company that issues bills and receives payments (ElectroCo, AquaCo, TopUpNet, NetCo) |
| Wallet | Customer account in EGP with available balance and held balance |
| LedgerEntry | One money movement; a balance is the sum of its entries |
| Hold | Money reserved for an unconfirmed payment |
| Payment | One bill payment; has an idempotency key and exactly one state |
| Fee / Commission | Service fee charged to customer / share of the fee paid to an agent |
| Settlement file | Biller's daily list of received payments |

Payment states: Initiated, FundsHeld, SentToBiller, Completed, Rejected, Failed, Unknown, Refunded.

Attribute names for core entities (fill in together):

- Wallet: 
- LedgerEntry: 
- Payment: 
- Biller: 
- FeeRule: 
