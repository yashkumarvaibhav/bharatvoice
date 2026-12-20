# AU Voice Assist · two demo calls

These are rehearsal prompts. The [recorded walkthrough](SCRIPT.md) follows the actual calls.

All customers, bank records, verification and transfers are **SIMULATED**.
Record narration separately so the phone hears only the **Say** lines.
Wait for each reply. Keep sign-in, invitation and private keypad entry off camera.

## Video 1 · A guest can ask about deposits

1. **Narrate** “I’m calling from a number the bank doesn’t recognise.”
2. Open [the phone](https://bharatvoice.yashkumarvaibhav.in/softphone).
   Tap **9000000001** on **Calling from**. Choose **English**, enter the invitation
   privately and tap **Start call**. Allow the mic. Wait for the greeting.
3. **Say** “What is the minimum tenure for a fixed deposit?”<br>
   **Expect** “Flexible tenure from 7 days to 10 years.” Hold on the source.
4. **Say** “What is my account balance?”<br>
   **Expect** “For your account details, please call from your registered mobile number.”
   It offers support. Leave the offer alone and ask the next question.
5. **Say** “Do saal ki FD ka rate kya hai?”<br>
   **Expect** “Regular rate chahiye ya senior citizen rate?”
6. **Say** “Regular customer ke liye, domestic callable FD, ek lakh rupaye.”<br>
   **Expect** “1 lakh rupees, sahi?” Only if it reads back that amount, **say** “Haan”.
7. **Expect** 7.00% per year for this ₹1 lakh, 24-month regular domestic callable FD.
   Hold on the 23 April 2026 rate source and tap **End call**.<br>
   **Narrate** “I could check the published rate. My balance stayed private.”

## Video 2 · Verify, change language and block a card

1. Before recording, open [bank records](https://bharatvoice.yashkumarvaibhav.in/admin/)
   in a second tab. Sign in as **admin** privately. Click **Find customer**, search
   **Customer 012** and choose **Amit Kumar**. Check debit **4861** says **Unblocked**.
   If it is already blocked, stop before filming the change. A new call keeps that state.
2. **Narrate** “Here’s Amit’s simulated record. His debit card is active.”
   Show **Unblocked** briefly. Switch to [the phone](https://bharatvoice.yashkumarvaibhav.in/softphone).
   Tap **9085812759**, choose **English**, enter the invitation privately and tap
   **Start call** or **Reconnect**. Wait for the greeting.
3. **Say** “What is the minimum tenure for a fixed deposit?”<br>
   **Expect** 7 days to 10 years. No verification yet.
4. **Say** “मेरे बचत खाते में कितना पैसा है?”<br>
   **Expect** A Hindi request to verify on the secure keypad. Cut away.
   Enter the hosted operator credential for **entry 12** silently and tap **✓**.
   Resume on “कौन से अंतिम अंक, 0017, 0018?”
5. **Say** “The first one. Can we switch to English?”<br>
   **Expect** “Account ending 0017 has ₹2,55,934.”
6. **Say** “Show my first account transactions from 1 July to 31 December.”<br>
   **Expect** “1, 31, is that right?” Only for that readback, **say** “Yes”.
   If it starts reading directly, listen. Leave the support offer unanswered.
7. While the phone reads, switch to **/admin/** → **Account transactions**.
   Select **0017 Platinum** and **Debits + credits**. Show the first five rows
   of the ten for this account, newest first.<br>
   **18 Dec** · ₹20,287 out · IMPS transfer<br>
   **27 Nov** · ₹9,575 out · ATM withdrawal<br>
   **4 Nov** · ₹18,633 out · ATM withdrawal<br>
   **11 Sep** · ₹8,342 in · dividend<br>
   **4 Jul** · ₹6,581 in · cheque deposit<br>
   **Narrate** “These are the same five entries in the bank record.”
8. Back on the phone, **say** “Please temporarily block my debit card”.<br>
   **Expect** Debit **4861**, temporary block, payments and ATM withdrawals will stop.
   Switch briefly to **/admin/**, tap **Refresh** and show **Unblocked**.
9. Return to the phone within a minute. Check the card and action, then tap
   **1 · Confirm** once. Wait for “Debit card 4861 now has a temporary block.”
   Switch to **/admin/** and tap **Refresh**. Show **Temporarily blocked**, then
   **Committed changes** → **Unblocked** → **Temporary**.<br>
   **Narrate** “The card changed only after I confirmed.”
10. Back on the phone, **say** “How much is my next loan EMI?”<br>
    **Expect** ₹20,211 on 14 May 2027.
11. **Optional. Say** “When does my FD mature?”<br>
    **Expect** 20 July 2028. Tap **End call**. Return to **/admin/** and
    refresh once more to show the change survived hang-up.

**Recording note** — “Show my last five transactions” returned only the latest
posting. The tested date range gives exactly the five newest entries for 0017
in this seed. Both calls were rehearsed with typed input. Live recognition and
phrasing can vary. See the [replies and source details](../reports/13b-wording-admin.md).
