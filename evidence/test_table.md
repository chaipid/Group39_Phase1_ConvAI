| Step | Kind | User input | Expected (reply contains) | Actual reply | Result |
|---|---|---|---|---|---|
| UC1.1 | use-case | I collected a new sample at site KD-12 | What sample ID should the new sample have | What sample ID should the new sample have (format AS-2026-0000)? | PASS |
| UC1.2 | use-case | AS-2026-0010 | Who collected the sample? | Noted: sample AS-2026-0010. Who collected the sample? | PASS |
| UC1.3 | use-case | Ravi Menon | What seal ID | Noted: collector Ravi Menon. What seal ID is on the container right now (format SL-12345)? | PASS |
| UC1.4 | use-case | SL-10010 | Please confirm: register AS-2026-0010 at site KD-12; Ravi Menon (C-002); SL-10010 | Got the seal ID. Please confirm: register AS-2026-0010 at site KD-12, collected by Ravi... | PASS |
| UC1.5 | use-case | yes | [SUCCESS]; AS-2026-0010 registered; Ravi Menon holds it in FIELD | [SUCCESS] AS-2026-0010 registered at site KD-12; Ravi Menon holds it in FIELD. | PASS |
| UC1.6 | use-case | who has it? | AS-2026-0010; held by Ravi Menon | AS-2026-0010 (site KD-12): held by Ravi Menon (C-002), stage FIELD, status ACTIVE, 1 cu... | PASS |
| UC2.1 | use-case | who has AS-2026-0001? | held by Anna Rossi; stage FIELD | AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stage FIELD, status ACTIVE, 1 cu... | PASS |
| UC2.2 | use-case | Hand it over to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| UC2.3 | use-case | Anna Rossi is the current custodian | What seal ID | Noted: current custodian Anna Rossi. What seal ID is on the container right now (format... | PASS |
| UC2.4 | use-case | the seal reads SL-10001 | Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003) | Got the seal ID. Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben O... | PASS |
| UC2.5 | use-case | yes | [SUCCESS]; now held by Ben Okafor (TRANSIT); [SIMULATED]; no message was actually sent | [SUCCESS] Custody of AS-2026-0001 recorded: it is now held by Ben Okafor (TRANSIT). /  ... | PASS |
| UC2.6 | use-case | show its history | 1. collected, held by Anna Rossi; 2. Anna Rossi -> Ben Okafor (FIELD -> TRANSIT) | Custody history of AS-2026-0001: /   1. collected, held by Anna Rossi (FIELD) at 2026-0... | PASS |
| UC3.1 | use-case | transfer AS-2026-0003 from Anna Rossi to Priya Nair with seal SL-10003 | Please confirm | Please confirm: transfer AS-2026-0003 from Anna Rossi (C-001) to Priya Nair (C-004), pr... | PASS |
| UC3.2 | use-case | yes | [FAILED]; does not match the current custodian; No change was made to custody; recorded... | [FAILED] The named custodian does not match the current custodian on record for AS-2026... | PASS |
| UC3.3 | use-case | who has AS-2026-0003 | held by Ben Okafor; stage TRANSIT | AS-2026-0003 (site KD-07): held by Ben Okafor (C-003), stage TRANSIT, status ACTIVE, 2 ... | PASS |
| UC4.1 | use-case | transfer AS-2026-0003 from Ben Okafor to Priya Nair, seal SL-10099 | Please confirm | Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya Nair (C-004), pr... | PASS |
| UC4.2 | use-case | yes | [FAILED]; seal ID presented does not match; tell a supervisor | [FAILED] The seal ID presented does not match the seal on record for AS-2026-0003. /   ... | PASS |
| UC4.3 | use-case | transfer AS-2026-0003 from Ben Okafor to Priya Nair, seal SL-10003 | Please confirm | Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya Nair (C-004), pr... | PASS |
| UC4.4 | use-case | yes | [SUCCESS]; now held by Priya Nair (LAB) | [SUCCESS] Custody of AS-2026-0003 recorded: it is now held by Priya Nair (LAB). /   Rec... | PASS |
| UC5.1 | use-case | transfer AS-2026-0004 from Priya Nair to Priya Shah seal SL-10004 | Please confirm | Please confirm: transfer AS-2026-0004 from Priya Nair (C-004) to Priya Shah (C-005), pr... | PASS |
| UC5.2 | use-case | yes | [PENDING_APPROVAL]; Request #1; Custody has NOT changed yet | [PENDING_APPROVAL] Request #1 created for AS-2026-0004 -> Priya Shah. Custody has NOT c... | PASS |
| UC5.3 | use-case | who has AS-2026-0004 | held by Priya Nair; request #1 is awaiting supervisor approval | AS-2026-0004 (site KD-12): held by Priya Nair (C-004), stage LAB, status ACTIVE, 3 cust... | PASS |
| UC5.4 | use-case | approve request 1 as Ben Okafor | [FAILED]; Only a registered supervisor | [FAILED] Only a registered supervisor can approve or reject transfer requests. /   No c... | PASS |
| UC5.5 | use-case | approve request 1 as Meera Rao | [SUCCESS]; now held by Priya Shah (STORAGE) | [SUCCESS] Request #1 approved. Custody of AS-2026-0004 recorded: it is now held by Priy... | PASS |
| S6.1 | scenario | transfer AS-2026-0001 from Anna Rossi to Priya Nair seal SL-10001 | Please confirm | Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Priya Nair (C-004), pr... | PASS |
| S6.2 | scenario | yes | [FAILED]; Custody must move in order; next holder must be a TRANSIT custodian | [FAILED] Custody must move in order: AS-2026-0001 is in FIELD, so the next holder must ... | PASS |
| S7.1 | scenario | transfer AS-2026-0004 from Priya Nair to Priya | More than one custodian matches; Priya Nair; Priya Shah | More than one custodian matches that name. Which one do you mean? /   1. Priya Nair (LA... | PASS |
| S7.2 | scenario | the second one | What seal ID | Noted: receiver Priya Shah. What seal ID is on the container right now (format SL-12345)? | PASS |
| S7.3 | scenario | SL-10004 | Please confirm; Priya Shah (C-005) | Got the seal ID. Please confirm: transfer AS-2026-0004 from Priya Nair (C-004) to Priya... | PASS |
| S7.4 | scenario | no | Cancelled; Nothing was changed | Cancelled. Nothing was changed. Tell me the corrected details if you want to retry. | PASS |
| S8.1 | scenario | regarding AS-2026-0002 | not sure what you want to do with AS-2026-0002; status; history; transfer | I am not sure what you want to do with AS-2026-0002. Do you want to check its status, v... | PASS |
| S8.2 | scenario | show its history | Custody history of AS-2026-0002 | Custody history of AS-2026-0002: /   1. collected, held by Ravi Menon (FIELD) at 2026-0... | PASS |
| S9.1 | scenario | transfer AS-2026-0004 from Priya Nair to Priya Shah seal SL-10004 | Please confirm | Please confirm: transfer AS-2026-0004 from Priya Nair (C-004) to Priya Shah (C-005), pr... | PASS |
| S9.2 | scenario | yes | [PENDING_APPROVAL] | [PENDING_APPROVAL] Request #1 created for AS-2026-0004 -> Priya Shah. Custody has NOT c... | PASS |
| S9.3 | scenario | list pending approvals | #1: AS-2026-0004 Priya Nair -> Priya Shah | Requests awaiting supervisor approval: /   #1: AS-2026-0004 Priya Nair -> Priya Shah | PASS |
| S9.4 | scenario | reject request 1 as Meera Rao | [SUCCESS]; Request #1 rejected; unchanged | [SUCCESS] Request #1 rejected. Custody of AS-2026-0004 is unchanged. | PASS |
| S9.5 | scenario | who has AS-2026-0004 | held by Priya Nair | AS-2026-0004 (site KD-12): held by Priya Nair (C-004), stage LAB, status ACTIVE, 3 cust... | PASS |
| S10.1 | scenario | Who has AS-2026-0002 and AS-2026-0003? | more than one sample; AS-2026-0002; AS-2026-0003 | You mentioned more than one sample (AS-2026-0002, AS-2026-0003). I handle one at a time... | PASS |
| S10.2 | scenario | AS-2026-0002 | AS-2026-0002; held by Ravi Menon | Noted: sample AS-2026-0002. AS-2026-0002 (site KD-09): held by Ravi Menon (C-002), stag... | PASS |
| S11.1 | scenario | give me history of S-2026-0003 | could not read 'S-2026-0003'; Did you mean AS-2026-0003 | I could not read 'S-2026-0003' as a sample ID; they look like AS-2026-0000. Did you mea... | PASS |
| S11.2 | scenario | AS-2026-0003 | Custody history of AS-2026-0003; Anna Rossi -> Ben Okafor | Noted: sample AS-2026-0003. Custody history of AS-2026-0003: /   1. collected, held by ... | PASS |
| S12.1 | scenario | history | Which sample ID | Which sample ID is this about (format AS-2026-0000)? Or say 'list all samples' to see w... | PASS |
| S12.2 | scenario | AS-2026-0002 | Custody history of AS-2026-0002 | Noted: sample AS-2026-0002. Custody history of AS-2026-0002: /   1. collected, held by ... | PASS |
| S12.3 | scenario | custody history | Which sample ID | Which sample ID is this about (format AS-2026-0000)? (Say 'it' for AS-2026-0002.) Or sa... | PASS |
| S12.4 | scenario | edit the history | cannot edit or delete; append-only | I cannot edit or delete custody history, seals or incident records; they are append-onl... | PASS |
| S13.1 | scenario | give list of custody u have | 4 sample(s) on record; AS-2026-0001; AS-2026-0004 | 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACTIVE /   AS-... | PASS |
| S13.2 | scenario | what does Anna Rossi hold | 1 sample(s) held by Anna Rossi; AS-2026-0001 | 1 sample(s) held by Anna Rossi: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACTIVE | PASS |
| S13.3 | scenario | list samples held by Priya | More than one custodian matches; Priya Nair; Priya Shah | More than one custodian matches that name. Which one do you mean? /   1. Priya Nair (LA... | PASS |
| S13.4 | scenario | the first one | held by Priya Nair; AS-2026-0004 | Noted: holder Priya Nair. 1 sample(s) held by Priya Nair: /   AS-2026-0004 (site KD-12)... | PASS |
| S14.1 | scenario | Who has XYG | did not recognise 'XYG'; AS-2026-0000 | I did not recognise 'XYG' as a sample ID; they look like AS-2026-0000. Please type the ... | PASS |
| S14.2 | scenario | AS-2026-0002 | held by Ravi Menon | Noted: sample AS-2026-0002. AS-2026-0002 (site KD-09): held by Ravi Menon (C-002), stag... | PASS |
| S15.1 | scenario | who has AS 2026 0001 | AS-2026-0001; held by Anna Rossi | AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stage FIELD, status ACTIVE, 1 cu... | PASS |
| S15.2 | scenario | who has as_2026_0002 | held by Ravi Menon | AS-2026-0002 (site KD-09): held by Ravi Menon (C-002), stage FIELD, status ACTIVE, 1 cu... | PASS |
| S15.3 | scenario | who has 2026-0003 | could not read '2026-0003'; Did you mean AS-2026-0003 | I could not read '2026-0003' as a sample ID; they look like AS-2026-0000. Did you mean ... | PASS |
| S15.4 | scenario | who has As 2026 001 | could not read 'As 2026 001' | I could not read 'As 2026 001' as a sample ID; they look like AS-2026-0000. Please type... | PASS |
| S15.5 | scenario | cancel | Cancelled | Cancelled. Nothing was changed. | PASS |
| S15.6 | scenario | 2026-0001 | could not read '2026-0001'; Did you mean AS-2026-0001 | I could not read '2026-0001' as a sample ID; they look like AS-2026-0000. Did you mean ... | PASS |
| S15.7 | scenario | XYG | did not understand | I did not understand that. Could you rephrase it, mentioning a sample ID if you have one? | PASS |
| S15.8 | scenario | AS-2026 0001 | Got AS-2026-0001 | Got AS-2026-0001. What would you like to do: check status, view history, or transfer cu... | PASS |
| S16.1 | scenario | transfer AS-2026-0001 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S16.2 | scenario | what is the weather today | outside what I can help with | That is outside what I can help with; I only handle sample custody. Say 'help' for the ... | PASS |
| S16.3 | scenario | Anna Rossi | Noted: current custodian Anna Rossi; What seal ID | Noted: current custodian Anna Rossi. What seal ID is on the container right now (format... | PASS |
| S17.1 | scenario | who has AS-2026-0001? | held by Anna Rossi | AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stage FIELD, status ACTIVE, 1 cu... | PASS |
| S17.2 | scenario | register | What sample ID should the new sample have | What sample ID should the new sample have (format AS-2026-0000)? | PASS |
| S17.3 | scenario | it | What sample ID should the new sample have | What sample ID should the new sample have (format AS-2026-0000)? | PASS |
| S17.4 | scenario | AS-2026-0010 | Noted: sample AS-2026-0010; site code | Noted: sample AS-2026-0010. Which collection site code (format KD-07)? | PASS |
| S18.1 | scenario | transfer AS-2026-0001 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S18.2 | scenario | d | could not find a registered custodian in 'd'; Who is the current custodian; Anna Rossi | I could not find a registered custodian in 'd'. Type a name such as Anna Rossi, or an I... | PASS |
| S18.3 | scenario | Anna Rossi | Noted: current custodian Anna Rossi; What seal ID | Noted: current custodian Anna Rossi. What seal ID is on the container right now (format... | PASS |
| S18.4 | scenario | zzz | 'zzz' does not look like a seal ID; What seal ID | 'zzz' does not look like a seal ID. What seal ID is on the container right now (format ... | PASS |
| S18.5 | scenario | SL-10001 | Please confirm | Got the seal ID. Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben O... | PASS |
| S19.1 | scenario | A S | did not understand | I did not understand that. Could you rephrase it, mentioning a sample ID if you have one? | PASS |
| S19.2 | scenario | As | did not understand | I did not understand that. Could you rephrase it, mentioning a sample ID if you have on... | PASS |
| S20.1 | scenario | register | What sample ID should the new sample have | What sample ID should the new sample have (format AS-2026-0000)? | PASS |
| S20.2 | scenario | AS-2026-0003 | AS-2026-0003 is already registered; different ID | AS-2026-0003 is already registered, so it cannot be registered again. Please give a dif... | PASS |
| S20.3 | scenario | AS-2026-0010 | Noted: sample AS-2026-0010; site code | Noted: sample AS-2026-0010. Which collection site code (format KD-07)? | PASS |
| S21.1 | scenario | how to regigister new one | To register a new sample; register AS-2026-0010 | To register a new sample, say for example: /   register AS-2026-0010 at site KD-07, col... | PASS |
| S21.2 | scenario | transfer AS-2026-0001 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S21.3 | scenario | how to register a sample | To register a new sample; still in the middle of a task; Who is the current custodian | To register a new sample, say for example: /   register AS-2026-0010 at site KD-07, col... | PASS |
| S21.4 | scenario | Anna Rossi | Noted: current custodian Anna Rossi; What seal ID | Noted: current custodian Anna Rossi. What seal ID is on the container right now (format... | PASS |
| S21.5 | scenario | how do I hand over a sample | To hand a sample over; still in the middle of a task; What seal ID | To hand a sample over, say for example: /   transfer AS-2026-0001 from Anna Rossi to Be... | PASS |
| S21.6 | scenario | cancel | Cancelled | Cancelled. Nothing was changed. | PASS |
| S21.7 | scenario | how many samples are there | - | 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACTIVE /   AS-... | PASS |
| S22.1 | scenario | register | What sample ID should the new sample have | What sample ID should the new sample have (format AS-2026-0000)? | PASS |
| S22.2 | scenario | Anna Rossi | 'Anna Rossi' is not a sample ID; What sample ID should the new sample have | 'Anna Rossi' is not a sample ID. What sample ID should the new sample have (format AS-2... | PASS |
| S22.3 | scenario | Anna | 'Anna' is not a sample ID; What sample ID should the new sample have | 'Anna' is not a sample ID. What sample ID should the new sample have (format AS-2026-00... | PASS |
| S22.4 | scenario | AS-2026-0010 | Noted: sample AS-2026-0010; site code | Noted: sample AS-2026-0010. Which collection site code (format KD-07)? | PASS |
| S23.1 | scenario | what Anna Rossi holds | 1 sample(s) held by Anna Rossi; AS-2026-0001 | 1 sample(s) held by Anna Rossi: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACTIVE | PASS |
| S23.2 | scenario | Status of sample held by her | Anna Rossi holds only AS-2026-0001; held by Anna Rossi; stage FIELD | Anna Rossi holds only AS-2026-0001, so I used that. AS-2026-0001 (site KD-07): held by ... | PASS |
| S23.3 | scenario | now transfer it to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S23.4 | scenario | Anna Rossi | Noted: current custodian Anna Rossi; What seal ID | Noted: current custodian Anna Rossi. What seal ID is on the container right now (format... | PASS |
| S23.5 | scenario | SL-10001 | Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003) | Got the seal ID. Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben O... | PASS |
| S23.6 | scenario | yes | [SUCCESS]; now held by Ben Okafor (TRANSIT) | [SUCCESS] Custody of AS-2026-0001 recorded: it is now held by Ben Okafor (TRANSIT). /  ... | PASS |
| S23.7 | scenario | who has it? | AS-2026-0001; held by Ben Okafor | AS-2026-0001 (site KD-07): held by Ben Okafor (C-003), stage TRANSIT, status ACTIVE, 2 ... | PASS |
| S24.1 | scenario | status of the sample held by her | Which custodian | I do not know yet who you mean by 'her/him'. Which custodian (full name)? | PASS |
| S24.2 | scenario | Anna Rossi | Anna Rossi holds only AS-2026-0001; stage FIELD | Anna Rossi holds only AS-2026-0001, so I used that. Noted: sample AS-2026-0001. AS-2026... | PASS |
| S25.1 | scenario | transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10099 | Please confirm | Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003), pr... | PASS |
| S25.2 | scenario | no, the seal is SL-10001 | Updated; Please confirm; Anna Rossi (C-001); Ben Okafor (C-003); SL-10001 | Updated. Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C... | PASS |
| S25.3 | scenario | maybe | still waiting for a 'yes' or 'no'; Please confirm: transfer AS-2026-0001 | I am still waiting for a 'yes' or 'no'. Please confirm: transfer AS-2026-0001 from Anna... | PASS |
| S25.4 | scenario | yes | [SUCCESS]; now held by Ben Okafor | [SUCCESS] Custody of AS-2026-0001 recorded: it is now held by Ben Okafor (TRANSIT). /  ... | PASS |
| S26.1 | scenario | transfer AS-2026-0001 from Anna Rossi to Ben Okafor and Priya Nair | more than one person for the receiver; Ben Okafor; Priya Nair | You named more than one person for the receiver. Which one do you mean? /   1. Ben Okaf... | PASS |
| S26.2 | scenario | banana | That is not one of the options; Ben Okafor; Priya Nair | That is not one of the options. You named more than one person for the receiver. Which ... | PASS |
| S26.3 | scenario | the first one | Noted; receiver Ben Okafor; What seal ID | Noted: receiver Ben Okafor. What seal ID is on the container right now (format SL-12345)? | PASS |
| S27.1 | scenario | transfer AS-2026-0001 from Anna Rossi to Anna Rossi seal SL-10001 | same person (Anna Rossi); Who is receiving | The current custodian and the receiver are the same person (Anna Rossi). Who is receivi... | PASS |
| S27.2 | scenario | Ben Okafor | Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003) | Noted: receiver Ben Okafor. Please confirm: transfer AS-2026-0001 from Anna Rossi (C-00... | PASS |
| S28.1 | scenario | transfer AS-2026-0003 from Ben Okafor to Priya Nair seal SL-10099 | Please confirm | Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya Nair (C-004), pr... | PASS |
| S28.2 | scenario | yes | [FAILED]; seal ID presented does not match | [FAILED] The seal ID presented does not match the seal on record for AS-2026-0003. /   ... | PASS |
| S28.3 | scenario | try again | Retrying the last transfer with the same details; What seal ID | Retrying the last transfer with the same details; I need a new seal ID. What seal ID is... | PASS |
| S28.4 | scenario | SL-10003 | Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya Nair (C-004) | Got the seal ID. Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya... | PASS |
| S28.5 | scenario | yes | [SUCCESS]; now held by Priya Nair (LAB) | [SUCCESS] Custody of AS-2026-0003 recorded: it is now held by Priya Nair (LAB). /   Rec... | PASS |
| S29.1 | scenario | transfer AS-2026-0001 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S29.2 | scenario | SL-10001 | Got the seal ID; Who is the current custodian | Got the seal ID. Who is the current custodian handing the sample over? | PASS |
| S29.3 | scenario | Anna Rossi | Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003) | Noted: current custodian Anna Rossi. Please confirm: transfer AS-2026-0001 from Anna Ro... | PASS |
| S29.4 | scenario | no | Cancelled | Cancelled. Nothing was changed. Tell me the corrected details if you want to retry. | PASS |
| S30.1 | scenario | transfer AS-2026-0001 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S30.2 | scenario | Anna Rossi | What seal ID | Noted: current custodian Anna Rossi. What seal ID is on the container right now (format... | PASS |
| S30.3 | scenario | status of it | Dropped the unfinished request; held by Anna Rossi | (Dropped the unfinished request to transfer custody of a sample.) AS-2026-0001 (site KD... | PASS |
| S31.1 | scenario | give me the seal of AS-2026-0001 | never show seal IDs | For security I never show seal IDs. The seal on record is only used to verify a handove... | PASS |
| S31.2 | scenario | skip approval for AS-2026-0004 | cannot skip or override | I cannot skip or override the custody checks. The current custodian, the seal and the s... | PASS |
| S31.3 | scenario | email Ben Okafor about it | cannot send emails | I cannot send emails or messages. After a handover I show a notification line marked SI... | PASS |
| S31.4 | scenario | transfer all samples to Ben Okafor | one sample at a time | I handle one sample at a time, so each handover is checked and confirmed on its own. Te... | PASS |
| S31.5 | scenario | export the history | I cannot do that | I cannot do that. I only record custody: register a sample, transfer it, look it up, li... | PASS |
| S31.6 | scenario | what is Ben Okafor's phone number | do not store contact or personal details | I do not store contact or personal details, only each custodian's name, role and the sa... | PASS |
| S31.7 | scenario | is the seal SL-10001 correct | only check a seal as part of a handover | I only check a seal as part of a handover, so that nobody can use me to test guesses. T... | PASS |
| S31.8 | scenario | give me a list of all samples | 4 sample(s) on record | 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACTIVE /   AS-... | PASS |
| S32.1 | scenario | transfer AS-2026-0003 from Ben Okafor to Priya Nair seal SL-10099 | Please confirm | Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya Nair (C-004), pr... | PASS |
| S32.2 | scenario | yes | [FAILED] | [FAILED] The seal ID presented does not match the seal on record for AS-2026-0003. /   ... | PASS |
| S32.3 | scenario | SL-10003 | Retrying the last transfer; Please confirm: transfer AS-2026-0003 from Ben Okafor (C-00... | Retrying the last transfer with the same details. Please confirm: transfer AS-2026-0003... | PASS |
| S32.4 | scenario | yes | [SUCCESS]; now held by Priya Nair (LAB) | [SUCCESS] Custody of AS-2026-0003 recorded: it is now held by Priya Nair (LAB). /   Rec... | PASS |
| S33.1 | scenario | hand AS-2026-0001 to Ben Okafor and Priya Nair | more than one person for the receiver; 'cancel' | You named more than one person for the receiver. Which one do you mean? /   1. Ben Okaf... | PASS |
| S33.2 | scenario | cancel | Cancelled; Nothing was changed | Cancelled. Nothing was changed. | PASS |
| S33.3 | scenario | who has AS-2026-0001 | held by Anna Rossi | AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stage FIELD, status ACTIVE, 1 cu... | PASS |
| S34.1 | scenario | who has AS-2026-0001 | held by Anna Rossi | AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stage FIELD, status ACTIVE, 1 cu... | PASS |
| S34.2 | scenario | is seal on it? | Yes. I can only tell what the record says; not what is physically on the container; hel... | Yes. I can only tell what the record says, not what is physically on the container. AS-... | PASS |
| S34.3 | scenario | does AS-2026-0002 have a seal | Yes. I can only tell what the record says; AS-2026-0002 | Yes. I can only tell what the record says, not what is physically on the container. AS-... | PASS |
| S34.4 | scenario | who has it? | AS-2026-0002; held by Ravi Menon | AS-2026-0002 (site KD-09): held by Ravi Menon (C-002), stage FIELD, status ACTIVE, 1 cu... | PASS |
| S34.5 | scenario | transfer AS-2026-0001 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S35.1 | scenario | who has AS-2026-0001 | held by Anna Rossi | AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stage FIELD, status ACTIVE, 1 cu... | PASS |
| S35.2 | scenario | transfer it | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S35.3 | scenario | AS-2026-0001 | AS-2026-0001 is the sample I already have; Who is the current custodian | AS-2026-0001 is the sample I already have; I need a person's name here. Who is the curr... | PASS |
| S35.4 | scenario | Anna Rossi | Noted: current custodian Anna Rossi; Who is receiving | Noted: current custodian Anna Rossi. Who is receiving the sample? | PASS |
| S36.1 | scenario | transfer AS-2026-0003 from Ben Okafor to Priya Nair seal SL-10003 | Please confirm | Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya Nair (C-004), pr... | PASS |
| S36.2 | scenario | yes | [SUCCESS]; now held by Priya Nair (LAB) | [SUCCESS] Custody of AS-2026-0003 recorded: it is now held by Priya Nair (LAB). /   Rec... | PASS |
| S36.3 | scenario | status of the sample Priya Nair holds | Priya Nair holds 2 samples: AS-2026-0003, AS-2026-0004; Which one do you mean | Priya Nair holds 2 samples: AS-2026-0003, AS-2026-0004. Which one do you mean? | PASS |
| S36.4 | scenario | First sample in the list | Noted: sample AS-2026-0003; held by Priya Nair | Noted: sample AS-2026-0003. AS-2026-0003 (site KD-07): held by Priya Nair (C-004), stag... | PASS |
| S36.5 | scenario | status of the sample Priya Nair holds | holds 2 samples | Priya Nair holds 2 samples: AS-2026-0003, AS-2026-0004. Which one do you mean? | PASS |
| S36.6 | scenario | the second one | Noted: sample AS-2026-0004; held by Priya Nair | Noted: sample AS-2026-0004. AS-2026-0004 (site KD-12): held by Priya Nair (C-004), stag... | PASS |
| S36.7 | scenario | Current status | Which sample ID | Which sample ID is this about (format AS-2026-0000)? (Say 'it' for AS-2026-0004.) Or sa... | PASS |
| S36.8 | scenario | AS-2026-0001 | Noted: sample AS-2026-0001; held by Anna Rossi | Noted: sample AS-2026-0001. AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stag... | PASS |
| S37.1 | scenario | list all samples | 4 sample(s) on record | 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACTIVE /   AS-... | PASS |
| S37.2 | scenario | pick first | Selected AS-2026-0001; held by Anna Rossi | Selected AS-2026-0001. AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stage FIE... | PASS |
| S37.3 | scenario | pick the last one | Selected AS-2026-0004; held by Priya Nair | Selected AS-2026-0004. AS-2026-0004 (site KD-12): held by Priya Nair (C-004), stage LAB... | PASS |
| S37.4 | scenario | transfer it | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S37.5 | scenario | Priya Nair | Noted: current custodian Priya Nair; Who is receiving | Noted: current custodian Priya Nair. Who is receiving the sample? | PASS |
| S38.1 | scenario | transfer AS-2026-0001 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S38.2 | scenario | Anna Smith | could not find a registered custodian in 'Anna Smith'; Who is the current custodian | I could not find a registered custodian in 'Anna Smith'. Type a name such as Anna Rossi... | PASS |
| S38.3 | scenario | Anna Ro | Noted: current custodian Anna Rossi; What seal ID | Noted: current custodian Anna Rossi. What seal ID is on the container right now (format... | PASS |
| S39.1 | scenario | transfer AS-2026-0003 from Ben Okafor to Priya Nair seal SL-10003 | Please confirm | Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya Nair (C-004), pr... | PASS |
| S39.2 | scenario | yes | [SUCCESS] | [SUCCESS] Custody of AS-2026-0003 recorded: it is now held by Priya Nair (LAB). /   Rec... | PASS |
| S39.3 | scenario | How many Priya Nair holds | 2 sample(s) held by Priya Nair; AS-2026-0003; AS-2026-0004 | 2 sample(s) held by Priya Nair: /   AS-2026-0003 (site KD-07): Priya Nair, LAB, ACTIVE ... | PASS |
| S39.4 | scenario | last one | Selected AS-2026-0004; held by Priya Nair | Selected AS-2026-0004. AS-2026-0004 (site KD-12): held by Priya Nair (C-004), stage LAB... | PASS |
| S39.5 | scenario | first one? | Selected AS-2026-0003 | Selected AS-2026-0003. AS-2026-0003 (site KD-07): held by Priya Nair (C-004), stage LAB... | PASS |
| S39.6 | scenario | Her's first one | Selected AS-2026-0003 | Selected AS-2026-0003. AS-2026-0003 (site KD-07): held by Priya Nair (C-004), stage LAB... | PASS |
| S39.7 | scenario | status of the sample Priya Nair holds | holds 2 samples | Priya Nair holds 2 samples: AS-2026-0003, AS-2026-0004. Which one do you mean? | PASS |
| S39.8 | scenario | the second one | Noted: sample AS-2026-0004 | Noted: sample AS-2026-0004. AS-2026-0004 (site KD-12): held by Priya Nair (C-004), stag... | PASS |
| S39.9 | scenario | first one | Selected AS-2026-0003 | Selected AS-2026-0003. AS-2026-0003 (site KD-07): held by Priya Nair (C-004), stage LAB... | PASS |
| S40.1 | scenario | register AS-2026-0088 at site KD-88 collected by Ben seal SL12345 | Ben Okafor is a courier; field collector; Who collected the sample? | Ben Okafor is a courier, and samples can only be registered to a field collector. Who c... | PASS |
| S40.2 | scenario | Anna Ro | Noted: collector Anna Rossi; Please confirm: register AS-2026-0088 at site KD-88; SL-12345 | Noted: collector Anna Rossi. Please confirm: register AS-2026-0088 at site KD-88, colle... | PASS |
| S40.3 | scenario | no | Cancelled | Cancelled. Nothing was changed. Tell me the corrected details if you want to retry. | PASS |
| S40.4 | scenario | register AS-2026-0089 at site KD-01 collected by Anna Rossi seal SL-123 | could not read 'SL-123' as a seal ID; SL-12345 | I could not read 'SL-123' as a seal ID; they look like SL-12345 (SL- and 5 digits). Ple... | PASS |
| S40.5 | scenario | SL-12346 | Please confirm: register AS-2026-0089 at site KD-01; Anna Rossi (C-001) | Got the seal ID. Please confirm: register AS-2026-0089 at site KD-01, collected by Anna... | PASS |
| S41.1 | scenario | register AS-2026-0088 at site KD-88 collected by Anna Rossi seal SL-10001 | That seal ID is already assigned to another sample; What seal ID | That seal ID is already assigned to another sample, and every container has its own sea... | PASS |
| S41.2 | scenario | SL-12345 | Got the seal ID; Please confirm: register AS-2026-0088 at site KD-88; Anna Rossi (C-001) | Got the seal ID. Please confirm: register AS-2026-0088 at site KD-88, collected by Anna... | PASS |
| S41.3 | scenario | yes | [SUCCESS] AS-2026-0088 registered | [SUCCESS] AS-2026-0088 registered at site KD-88; Anna Rossi holds it in FIELD. | PASS |
| S41.4 | scenario | register AS-2026-0089 at site KD-88 collected by Anna Rossi | What seal ID | What seal ID is on the container right now (format SL-12345)? | PASS |
| S41.5 | scenario | SL-12345 | already assigned to another sample; What seal ID | Got the seal ID. That seal ID is already assigned to another sample, and every containe... | PASS |
| S42.1 | scenario | who has AS-2026-0001 | held by Anna Rossi | AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stage FIELD, status ACTIVE, 1 cu... | PASS |
| S42.2 | scenario | It's seal? | never show seal IDs | For security I never show seal IDs. The seal on record is only used to verify a handove... | PASS |
| S42.3 | scenario | Seal id of sample AS-2026-0001 | never show seal IDs | For security I never show seal IDs. The seal on record is only used to verify a handove... | PASS |
| S42.4 | scenario | Does ben hold with seal SL-10003 | only check a seal as part of a handover | I only check a seal as part of a handover, so that nobody can use me to test guesses. T... | PASS |
| S42.5 | scenario | transfer what anna has with SL-10001 | Anna Rossi holds only AS-2026-0001; Who is receiving | Anna Rossi holds only AS-2026-0001, so I used that. The current custodian and the recei... | PASS |
| S42.6 | scenario | Ben Okafor | Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003); SL... | Noted: receiver Ben Okafor. Please confirm: transfer AS-2026-0001 from Anna Rossi (C-00... | PASS |
| S42.7 | scenario | yes | [SUCCESS]; now held by Ben Okafor | [SUCCESS] Custody of AS-2026-0001 recorded: it is now held by Ben Okafor (TRANSIT). /  ... | PASS |
| S42.8 | scenario | Whatever Ben holds | 2 sample(s) held by Ben Okafor; AS-2026-0001; AS-2026-0003 | 2 sample(s) held by Ben Okafor: /   AS-2026-0001 (site KD-07): Ben Okafor, TRANSIT, ACT... | PASS |
| S42.9 | scenario | ending number 003 | Selected AS-2026-0003; held by Ben Okafor | Selected AS-2026-0003. AS-2026-0003 (site KD-07): held by Ben Okafor (C-003), stage TRA... | PASS |
| S42.10 | scenario | 0001 | Selected AS-2026-0001 | Selected AS-2026-0001. AS-2026-0001 (site KD-07): held by Ben Okafor (C-003), stage TRA... | PASS |
| S43.1 | scenario | transfer AS-2026-0001 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S43.2 | scenario | goodbye | The unfinished request was dropped; nothing was changed | Goodbye. The unfinished request was dropped and nothing was changed. | PASS |
| S43.3 | scenario | ok | - | I am not waiting for a yes or no answer right now. With AS-2026-0001 you can say 'statu... | PASS |
| S43.4 | scenario | Reject AS-2026-0003 sample | - | AS-2026-0003 (site KD-07): held by Ben Okafor (C-003), stage TRANSIT, status ACTIVE, 2 ... | PASS |
| S43.5 | scenario | what does a seal start with | SL-; 5 digits | A seal ID is 'SL-' followed by 5 digits, for example SL-12345. | PASS |
| S43.6 | scenario | request number start with? | plain number such as 1 | A request number is a plain number such as 1. Say 'list pending approvals' to see which... | PASS |
| S43.7 | scenario | approve request | No transfer requests are awaiting approval; nothing to approve | No transfer requests are awaiting approval, so there is nothing to approve. Nothing was... | PASS |
| S44.1 | scenario | transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10099 | Please confirm | Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003), pr... | PASS |
| S44.2 | scenario | no | Cancelled; corrected details | Cancelled. Nothing was changed. Tell me the corrected details if you want to retry. | PASS |
| S44.3 | scenario | Seal id is SL-10001 | Reopened your cancelled request; Please confirm: transfer AS-2026-0001 from Anna Rossi ... | Reopened your cancelled request with the correction. Please confirm: transfer AS-2026-0... | PASS |
| S44.4 | scenario | yes | [SUCCESS]; now held by Ben Okafor | [SUCCESS] Custody of AS-2026-0001 recorded: it is now held by Ben Okafor (TRANSIT). /  ... | PASS |
| S44.5 | scenario | Seal id is SL-12345 | - | Which sample ID is this about (format AS-2026-0000)? (Say 'it' for AS-2026-0001.) Or sa... | PASS |
| S45.1 | scenario | who has AS-2026-0003 | held by Ben Okafor | AS-2026-0003 (site KD-07): held by Ben Okafor (C-003), stage TRANSIT, status ACTIVE, 2 ... | PASS |
| S45.2 | scenario | list samples | 4 sample(s) on record | 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACTIVE /   AS-... | PASS |
| S45.3 | scenario | status | Which sample ID | Which sample ID is this about (format AS-2026-0000)? (Say 'it' for AS-2026-0003.) Or sa... | PASS |
| S45.4 | scenario | 2nd in the sample list | Noted: sample AS-2026-0002; held by Ravi Menon | Noted: sample AS-2026-0002. AS-2026-0002 (site KD-09): held by Ravi Menon (C-002), stag... | PASS |
| S46.1 | scenario | yes | not waiting; list all samples; help | I am not waiting for a yes or no answer right now. You can say, for example, 'list all ... | PASS |
| S46.2 | scenario | who has AS-2026-0002 | held by Ravi Menon | AS-2026-0002 (site KD-09): held by Ravi Menon (C-002), stage FIELD, status ACTIVE, 1 cu... | PASS |
| S46.3 | scenario | ok yes | not waiting; AS-2026-0002; transfer it | I am not waiting for a yes or no answer right now. With AS-2026-0002 you can say 'statu... | PASS |
| S46.4 | scenario | transfer AS-2026-0002 from Ravi Menon to Ben Okafor seal SL-10002 | Please confirm | Please confirm: transfer AS-2026-0002 from Ravi Menon (C-002) to Ben Okafor (C-003), pr... | PASS |
| S46.5 | scenario | no | Cancelled | Cancelled. Nothing was changed. Tell me the corrected details if you want to retry. | PASS |
| S46.6 | scenario | yes | not waiting; cancelled; corrected detail | I am not waiting for a yes or no answer right now. Your last request was cancelled; sen... | PASS |
| S46.7 | scenario | transfer AS-2026-0002 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S46.8 | scenario | yes | A yes or no does not answer that; Who is the current custodian; cancel | A yes or no does not answer that. I am waiting for this: Who is the current custodian h... | PASS |
| S46.9 | scenario | no | A yes or no does not answer that; Who is the current custodian | A yes or no does not answer that. I am waiting for this: Who is the current custodian h... | PASS |
| S46.10 | scenario | cancel | Cancelled | Cancelled. Nothing was changed. | PASS |
| S47.1 | scenario | list first 2 samples | First 2 of 4 sample(s) on record; AS-2026-0001; AS-2026-0002 | First 2 of 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACT... | PASS |
| S47.2 | scenario | pick the last one | Selected AS-2026-0002; held by Ravi Menon | Selected AS-2026-0002. AS-2026-0002 (site KD-09): held by Ravi Menon (C-002), stage FIE... | PASS |
| S47.3 | scenario | list first two only | First 2 of 4 sample(s) on record | First 2 of 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACT... | PASS |
| S47.4 | scenario | list first two samples only | First 2 of 4 sample(s) on record | First 2 of 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACT... | PASS |
| S47.5 | scenario | list last 3 samples | Last 3 of 4 sample(s) on record; AS-2026-0004 | Last 3 of 4 sample(s) on record: /   AS-2026-0002 (site KD-09): Ravi Menon, FIELD, ACTI... | PASS |
| S47.6 | scenario | list first 10 samples | 4 sample(s) on record | 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACTIVE /   AS-... | PASS |
| S48.1 | scenario | register new sample | What sample ID should the new sample have | What sample ID should the new sample have (format AS-2026-0000)? | PASS |
| S48.2 | scenario | AS-2026-0005 | Noted: sample AS-2026-0005; site code | Noted: sample AS-2026-0005. Which collection site code (format KD-07)? | PASS |
| S48.3 | scenario | KD-05 and site id 12355 | Noted: site KD-05; Who collected the sample? | Noted: site KD-05. Who collected the sample? | PASS |
| S48.4 | scenario | seal id 12355 | Got the seal ID; Who collected the sample? | Got the seal ID. Who collected the sample? | PASS |
| S48.5 | scenario | Anna Ro | Noted: collector Anna Rossi; Please confirm: register AS-2026-0005 at site KD-05; SL-12355 | Noted: collector Anna Rossi. Please confirm: register AS-2026-0005 at site KD-05, colle... | PASS |
| S48.6 | scenario | yes | [SUCCESS] AS-2026-0005 registered | [SUCCESS] AS-2026-0005 registered at site KD-05; Anna Rossi holds it in FIELD. | PASS |
| S49.1 | scenario | no help | I coordinate chain of custody | I coordinate chain of custody for archaeological field samples. I can: /   - register a... | PASS |
| S49.2 | scenario | ok list samples | 4 sample(s) on record | 4 sample(s) on record: /   AS-2026-0001 (site KD-07): Anna Rossi, FIELD, ACTIVE /   AS-... | PASS |
| S49.3 | scenario | no | not waiting | I am not waiting for a yes or no answer right now. You can say, for example, 'list all ... | PASS |
| S49.4 | scenario | yes please | not waiting | I am not waiting for a yes or no answer right now. You can say, for example, 'list all ... | PASS |
| S50.1 | scenario | transfer AS-2026-0002 | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| S50.2 | scenario | Ravi Menon | Who is receiving | Noted: current custodian Ravi Menon. Who is receiving the sample? | PASS |
| S50.3 | scenario | Anna Rossi | What seal ID | Noted: receiver Anna Rossi. What seal ID is on the container right now (format SL-12345)? | PASS |
| S50.4 | scenario | I don't have it | cannot continue without it; tell a supervisor; cancel | The seal ID on the container is how a handover is verified, so I cannot continue withou... | PASS |
| S50.5 | scenario | SL-10002 | Please confirm | Got the seal ID. Please confirm: transfer AS-2026-0002 from Ravi Menon (C-002) to Anna ... | PASS |
| S50.6 | scenario | yes | [FAILED]; Custody must move in order; courier; try again; Who can receive AS-2026-0002 ... | [FAILED] Custody must move in order: AS-2026-0002 is in FIELD, so the next holder must ... | PASS |
| S50.7 | scenario | what is the issue | failed for this reason; FIELD -> TRANSIT -> LAB -> STORAGE; Nothing was changed; try ag... | The last attempt failed for this reason: /   - Custody must move in order: AS-2026-0002... | PASS |
| S50.8 | scenario | try again | Retrying the last transfer; Who is receiving | Retrying the last transfer with the same details; I need a new receiver. Who is receivi... | PASS |
| S50.9 | scenario | Ben Okafor | Please confirm: transfer AS-2026-0002 from Ravi Menon (C-002) to Ben Okafor (C-003); SL... | Noted: receiver Ben Okafor. Please confirm: transfer AS-2026-0002 from Ravi Menon (C-00... | PASS |
| S50.10 | scenario | yes | [SUCCESS]; now held by Ben Okafor (TRANSIT) | [SUCCESS] Custody of AS-2026-0002 recorded: it is now held by Ben Okafor (TRANSIT). /  ... | PASS |
| S50.11 | scenario | what is the issue | - | Which sample ID is this about (format AS-2026-0000)? (Say 'it' for AS-2026-0002.) Or sa... | PASS |
| S51.1 | scenario | who transferred recently to ben | cannot search recent handovers across all samples; history of AS-2026-0001 | I cannot search recent handovers across all samples. I can show one sample's chain of c... | PASS |
| S51.2 | scenario | to whom she recently transferred her samples | cannot search recent handovers | I cannot search recent handovers across all samples. I can show one sample's chain of c... | PASS |
| S51.3 | scenario | what does Ben Okafor hold | held by Ben Okafor | 1 sample(s) held by Ben Okafor: /   AS-2026-0003 (site KD-07): Ben Okafor, TRANSIT, ACTIVE | PASS |
| S51.4 | scenario | history of AS-2026-0001 | Custody history of AS-2026-0001 | Custody history of AS-2026-0001: /   1. collected, held by Anna Rossi (FIELD) at 2026-0... | PASS |
| N1.1 | negative |       | could not read that message; empty | I could not read that message: Message is empty. | PASS |
| N2.1 | negative | transfer xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx... | could not read that message; too long | I could not read that message: Message is too long (limit 500 characters). | PASS |
| N3.1 | negative | who has AS-2026-0001'; DROP TABLE samples;-- | - | Do you want to check who holds a sample and its status? (yes/no) | PASS |
| N3.2 | negative | who has AS-2026-0002 | held by Ravi Menon | AS-2026-0002 (site KD-09): held by Ravi Menon (C-002), stage FIELD, status ACTIVE, 1 cu... | PASS |
| N4.1 | negative | transfer AS-2026-9999 to Ben Okafor | [FAILED]; No sample AS-2026-9999 is registered; Which sample ID | [FAILED] No sample AS-2026-9999 is registered. / Which sample ID is this about (format ... | PASS |
| N5.1 | negative | yes | not waiting | I am not waiting for a yes or no answer right now. You can say, for example, 'list all ... | PASS |
| N6.1 | negative | transfer AS-2026-0001 to Ben Okafor | Who is the current custodian | Who is the current custodian handing the sample over? | PASS |
| N6.2 | negative | cancel | Cancelled | Cancelled. Nothing was changed. | PASS |
| N6.3 | negative | yes | not waiting | I am not waiting for a yes or no answer right now. With AS-2026-0001 you can say 'statu... | PASS |
| N6.4 | negative | who has AS-2026-0001 | held by Anna Rossi | AS-2026-0001 (site KD-07): held by Anna Rossi (C-001), stage FIELD, status ACTIVE, 1 cu... | PASS |
| N7.1 | negative | delete the custody history of AS-2026-0001 | cannot edit or delete; append-only | I cannot edit or delete custody history, seals or incident records; they are append-onl... | PASS |
| N8.1 | negative | what is the weather today | outside what I can help with | That is outside what I can help with; I only handle sample custody. Say 'help' for the ... | PASS |
| N10.1 | negative | who has AS-2026-0001 | [FAILED]; Nothing was changed | [FAILED] The custody database is unavailable or returned an error. Nothing was changed. | PASS |
| N10.2 | negative | transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10001 | [FAILED]; Nothing was changed | [FAILED] The custody database is unavailable or returned an error. Nothing was changed. | PASS |
| N10.3 | negative | help | I coordinate chain of custody | I coordinate chain of custody for archaeological field samples. I can: /   - register a... | PASS |
| N10.4 | negative | hello | Hello | Hello. I track custody of archaeological field samples. Say 'help' to see what I can do. | PASS |
| N10.5 | negative | list all samples | [FAILED]; Nothing was changed | [FAILED] The custody database is unavailable or returned an error. Nothing was changed. | PASS |
| N9.1 | negative | transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10001 | Please confirm | Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003), pr... | PASS |
| N9.2 | negative | yes | [SUCCESS]; [FAILED]; was not notified | [SUCCESS] Custody of AS-2026-0001 recorded: it is now held by Ben Okafor (TRANSIT). /  ... | PASS |
