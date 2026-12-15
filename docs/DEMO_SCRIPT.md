# Demo script

Before the call: `reset_demo`, then `brand_demo` with the client's name and city. Open `/demo/` and share the browser tab.
Turn on **Explain** in the top bar if the audience is new to software. The **Tour** button runs every flow below automatically –
you can just talk while pressing *Next*.

Talk in operator language: **accreditation, occupancy, collections, no-shows, front-desk load**. Don't explain technology.

## Full walkthrough (15 minutes) – "follow the patient and the money"

| # | Screen | What to show | Talking point |
|---|---|---|---|
| 1 | Demo Hub | Banner | "Your HIS stays. We add the layers it doesn't do well – patients, management, quality." |
| 2 | Website home | Emergency strip, Book / Call / WhatsApp | "A patient on a phone finds the emergency number and booking in one second." |
| 3 | Book | Department → doctor → time | "Three taps. Only real free slots – no double booking, no phone call." |
| 4 | Confirmation | WhatsApp preview, Add to calendar | "Confirmation goes on WhatsApp. That removes the 'is my appointment confirmed?' calls." |
| 5 | Front desk OPD board | The new booking, *Arrived + token* | "Every source lands on one board. One click gives a token." |
| 6 | Token screen | Open `/opd/tokens/` | "On the waiting-room TV. Fewer people at the desk asking 'when is my turn?'" |
| 7 | Doctor queue | Call next, mark done, follow-up 2 weeks | "The follow-up date creates a reminder automatically – patients come back." |
| 8 | WhatsApp assistant | Type *book*, reply with numbers | "At 11 pm a patient books on WhatsApp. It's already on tomorrow's OPD board." |
| 9 | WhatsApp assistant | *My father has chest pain* | "Safety first: emergency number and 108 immediately, staff alerted. It never gives medical advice." |
| 10 | CRM pipeline | Drag a card, follow-ups due | "Camp leads, call-backs, referrals – nothing lost. You see which camp actually brings patients." |
| 11 | Bed board | Click a vacant bed → admit | "How full are we? One look. It can sync from your HIS." |
| 12 | MIS dashboard | Tiles, change date range | "The owner's whole hospital on the phone: OPD, occupancy, collections, TPA outstanding." |
| 13 | Import from HIS | Upload `sample_data/opd_register_from_HIS.csv`, map, preview (2 bad rows flagged), import | "We start with the exports your HIS already gives. No integration project to begin." |
| 14 | Exceptions panel | Ward >90%, doctor with high no-shows, old TPA claims | "It tells you what to act on today." |
| 15 | NABH readiness | Chapter bars, countdown | "Are we ready for the assessor? Which chapter, which owner, what's late." |
| 16 | Documents | Review due tab | "No expired SOP on assessment day – owners get alerts before review." |
| 17 | Audit → CAPA | Open an audit, raise CAPA on a finding | "Every finding gets an owner, a date and closure evidence." |
| 18 | Quality indicators | Trend vs target | "Exactly what assessors ask for – monthly trends." |
| 19 | Automations | Run "Reminder the evening before" | "Reminders cut no-shows; 'doctor running late' messages calm the waiting room." |
| 20 | Locked features | Click one → I'm interested | "Start small on top of your HIS; grow into payments, ABHA, teleconsultation." |

Close: "Which of these problems costs you the most today – no-shows, empty beds, slow collections or NABH preparation? We start there."

## Short versions (Tour menu)

### Website & booking (3 min)
Emergency strip → Book/Call/WhatsApp → call-back form becomes a CRM lead → find a doctor filters → booking → WhatsApp confirmation → chat widget.
*Point:* "More bookings without more phone lines."

### Management MIS (3 min)
Date filter → KPI tiles (tap 'i' to show how each is calculated) → trends → exceptions → morning WhatsApp summary and PDF → HIS import.
*Point:* "Daily numbers without waiting for the accounts team."

### NABH tracker (3 min)
Overall readiness and countdown → chapters → HIC checklist with evidence upload → documents due → CAPA → mock assessment PDF.
*Point:* "Accreditation readiness you can see, owner by owner. Accreditation decisions are made by NABH – this keeps you prepared."

### AI assistant (2 min)
Ask about the full body check (show the source) → book through chat → ask for a tablet (refused) → chest pain (emergency rule).
*Point:* "Answers 24x7 from your own information, books real slots, and never plays doctor."

## Handy tips
- If you clicked around a lot, `reset_demo` (or the reset button as Admin) restores everything in ~30 seconds.
- The OPD sample import file has two rows with errors on purpose – show the validation.
- Every message is a preview: "Open in WhatsApp" lets staff send it by hand; auto-send is the full version.
