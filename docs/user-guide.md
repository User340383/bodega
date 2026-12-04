# User guide

This guide is for the shop owner who uses Bodega. It shows how to do each main task in the app.

**Open the app:** <https://bodega-web-7r8o.onrender.com>. It works on a phone or a computer browser. If the app has not been used for a while, the first page can take up to a minute to load.

## 1. Sign in

1. Open the app. The **Bodega** sign-in page asks for your access code.
2. Type the code in **Access code** and press **Sign in**.

- If the code is wrong, you see "That access code is not correct." Check it and try again.
- After 10 wrong codes in 15 minutes, sign-in is blocked for 15 minutes. This protects your sales.
- You stay signed in until you close the browser tab. On a shared computer, close the tab when you are done.

At the top of every page are the menu links **Capture**, **Pending drafts**, **History** and **Analysis**.

## 2. Record a day's sales

Open **Capture**. Choose the **Sale date**; it cannot be in the future. Then pick one of three ways.

Do not include customer names, phone numbers or other personal details. The notice on the page reminds you. Bodega also hides phone numbers and email addresses before anything reaches the AI.

### From a photo of your sales page

1. Choose **Photo**, then **Photo of your sales page**, and take or pick a JPEG or PNG picture (up to 10 MB).
2. Press **Read photo**. A progress message appears while the AI reads it, which can take up to about a minute.
3. The draft opens for review (section 3).

For the best result, use good light, lay the page flat, and fit the whole page in the frame. If the photo cannot be read, you see "We could not read this photo…" with **Retake photo**, and you can also type the sales instead.

### From text

1. Choose **Text** and type or paste the sales into **Sales text**, one item per line, for example:
   ```
   Bread 3 1.50
   Milk 2 2.25
   ```
2. Press **Read text**. The draft opens for review.

### Typed by hand, with no AI

1. Choose **Enter manually**.
2. For each item, fill in the item name, quantity and unit price. Use **Add row** for more items.
3. Press **Save sales**. The sales are saved straight away. Nothing is sent to the AI.

Use this whenever you prefer, or when the AI is unavailable.

## 3. Review and confirm a draft

Sales read by the AI are only a **draft**. Nothing is saved to your history until you confirm it. The review page shows your photo or text beside the draft table.

- **No mark:** the AI is confident. Still glance at it.
- **Please verify:** the AI is unsure. Check the value, then tick its box or correct it.
- **Could not read — enter value:** the AI could not read it. Type the value.
- To fix a mistake, edit the cell. To remove a line, use **Remove row**. To add a missing line, use **Add row**.

**Confirm sales** turns on only when every row is valid and every "Please verify" value is ticked or edited. Then press it. The sales are saved once, even if you press twice.

- Quantities must be above zero, with at most 2 decimals (for example 1.5 pounds of rice).
- Prices cannot be negative.
- To throw a draft away, use **Discard this draft**.

If the AI is down, you see "We could not read this right now. You can type the sales below." Your text or photo is kept, and you can type the sales into the empty table with **Add row**.

## 4. Finish later: pending drafts

Open **Pending drafts** to see captures you have not confirmed yet, even from another day or device.

- **Open** a draft to review and confirm it.
- **Discard** removes it.
- Unconfirmed drafts are deleted automatically after 30 days.

## 5. See your sales history

Open **History** to see your confirmed sales, the last 28 days by default.

- Change the dates with **From** and **To**, then press **Refresh history**.
- Use **Older records** and **Newer records** to page through long periods.
- To delete one capture, press **Delete submission** on its first line, type **DELETE**, and press **Delete**.

## 6. See estimates and restocking advice

Open **Analysis** (the **Results dashboard**).

- **What you need first:** at least 7 days with confirmed sales in the last 28 days. Until then the page tells you how many days you have so far.
- **For each item:**
  - the average sold per logged day, over your latest 7 days with sales;
  - the trend, **UP**, **DOWN** or **STABLE**, which needs 14 logged days;
  - the **suggested stock** for your next 7 selling days.
- **The chart:** shows daily sales. Hover or tap a date to see exact values.
- **Restocking advice:** press **Get restocking advice**, which can take up to 15 seconds. The advice is checked against the numbers on the page before it is shown. If AI wording is not available, you get **Standard advice** built from the same numbers.
- **Another date:** pick an **Analysis date** to look back in time. **Use today** returns to today.

Bodega does not know what is on your shelves. Always check your stock before you buy; the page reminds you.

## 7. Delete all your data

At the bottom of **History**, **Delete all my sales data** removes every sale, draft, photo and text you have stored.

1. Press **Delete all data**.
2. Type **DELETE** exactly.
3. Press **Delete all data** again.

The page reports how many records were deleted. This cannot be undone. Anything else you type, or **Cancel**, deletes nothing.

## 8. If something goes wrong

| You see | What to do |
|---|---|
| "Please sign in again." | Your session ended. Sign in with the access code. |
| "This is taking too long. Check your connection and try again." | Check your internet connection and try again. Nothing was lost. |
| "We could not read this photo…" | Retake the photo in good light with the page flat, or type the sales. |
| "We could not read this right now. You can type the sales below." | The AI is unavailable. Type the sales in the table; your input was kept. |
| "Server busy." | Wait a moment and try again. Your draft was kept. |
| The page loads slowly the first time | The app was asleep. Wait up to a minute; later pages are fast. |
