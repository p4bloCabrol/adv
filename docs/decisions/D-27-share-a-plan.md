# D-27 · Share a plan: as text through the phone's share menu, then as an image

**Status:** accepted · 2026-12-17

- **Context:** Pablo asked to send a plan to WhatsApp or social networks. Checked on 2026-12-17: the Web Share API (`navigator.share`) opens the phone's share menu, but it and the Clipboard API only exist over HTTPS or on `localhost`; Google Maps URLs (`https://www.google.com/maps/dir/?api=1…`) open a route in Google Maps with no key and no cost; Places content shown without a Google map needs the Google Maps credit (D-22).
- **Decision:**
  - Each plan card and the confirmation screen get a "Compartir" button. It builds a plain-text message: the title, the day and time of day, each step (time, name, where, cost), the summary and a Google Maps link with the route.
  - It uses `navigator.share` when the browser has it. Otherwise it copies the text with the Clipboard API. Without either (plain HTTP on the LAN), it shows the text with a "Copiar" button that uses `document.execCommand('copy')`, deprecated but the only copy that works there; if the browser refuses, the text is copied by hand. Closing the share menu does nothing.
  - Google Places content stays in the app and on Google's map: a Places step goes into the text as only its time, its cost and "Lugar en el link de Google Maps" (not even the model's line about it, written from Places data), and the Maps link opens the venue by its `place_id` (D-06, D-22). Nothing goes to the server, and no library is added.
  - First the text, in its own PR. Then the image, in another one: a card drawn with canvas and shared as a file. The image shows agenda data only; Places steps point to the Maps link.
  - A link that shows a preview card when pasted needs the published site and a page per plan, so it waits for stage 8.
- **Discarded:** a sharing library (Web Share is built into the browser); a `wa.me` link (WhatsApp only).
- **Revisit if:** plans get a public page (stage 8).

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-27.
