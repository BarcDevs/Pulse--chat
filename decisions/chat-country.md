# Decisions - Chat Country

Load only when following a link from [[decisions/index]] or when the task touches which country's hotline numbers the chat quotes.

---

## 24/11/2026 - The chat service decides the country from the raw profile location; no location means Israel; unknown means the GLOBAL set

**Decision:** Node sends the raw profile location as `context.location` (free text, or null) and sends no country. The chat service decides the country from that text, so "Tel Aviv" can resolve to Israel and "Chicago, IL" is Chicago, USA. No location means Israel (IL), because Pulse is an Israeli product. A location the service cannot resolve, or a country with no vetted entry, gets the GLOBAL hotline set (the findahelpline.com directory plus the local emergency number), never "no numbers".

**Why over alternatives:** Node mapping location to a country with an alias list was rejected: it cannot recognize cities or ambiguous text like "IL", and it sent null for unknown, which meant no number was quoted. Model-side resolution was chosen. Superseded in the same conversation: first Node mapped by an alias list and sent null for unknown (replaced), then the default became IL.

**How to apply:** The owner must confirm the IL/US/global hotline table before launch; the numbers are NOT owner-verified yet. The contract field is in `docs/chat-contract.md`; the Node side only forwards the raw text (`pulse--server`).

**Source:** Bar, 2026-11-24, Pulse chat session, as first recorded in the client: "reply 1 > Anything else, or an empty location, sends null, which means the assistant quotes no phone number No, the default location should be Israel, not USA." Later the same day Bar moved country resolution to the chat service and added the GLOBAL set for unknown locations.

---
