# PayLink – Non-Functional Requirements

| ID    | Quality        | Requirement                                                                                     |
| ----- | -------------- | ----------------------------------------------------------------------------------------------- |
| NFR-1 | Performance    | The system processes 100 payments per second, sustained for 1 minute, against the mock billers. |
| NFR-2 | Responsiveness | When a live biller does not answer, the payment becomes Unknown within the 10 s timeout         |
