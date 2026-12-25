# Rubric v0.3

Changed from v0.2: one rule added to the R3 criteria (a sentence that only denies
using a service does not cover it), agreed on 24 December 2026; nothing else changed.

Seven issue types. Each finding names one type, gives the location that type
requires, and cites the evidence in the bundle that supports it.

## Issue types

| ID | Issue type | Definition | Evidence | Location |
| --- | --- | --- | --- | --- |
| R1 | Missing disclosure | The notice omits a core element: purposes of use, third-party sharing, retention, user rights or a contact. A purpose counts as stated only if a sentence says why information is collected or used; a description of a service does not count. | Notice | The missing element: purposes, third-party sharing, retention, user rights or contact |
| R2 | Open-ended purpose | A purpose sentence containing a listed catch-all phrase, not narrowed elsewhere in the same section (see R2 criteria) | Notice | The exact sentence, quoted |
| R3 | Undisclosed third party | A third-party domain receives data but is not covered by the notice (see R3 criteria) | Requests + notice | The third party's domain |
| R4 | Tracking before consent | Non-essential cookies set or tracking requests sent before the visitor makes a choice | Before choice | The cookie name or request domain |
| R5 | Rejection not honoured | Non-essential tracking continues after the visitor rejects it | After Reject | The cookie name or request domain |
| R6 | Unequal choice | Rejecting is harder than accepting on the banner's first screen (see R6 criteria) | Banner, first screen | `consent_banner` |
| R7 | Claim contradicted | The notice makes a specific claim that observed behaviour contradicts | Notice + any visit | The claim sentence, quoted, plus the contradicting cookie or domain |

## R2 criteria

A sentence is an R2 finding only if all three hold:

1. It states a purpose for using personal data.
2. It contains a phrase from this closed list: "any purpose", "any other purpose",
   "any lawful purpose", "other purposes", "other business purposes",
   "as we see fit", "as we deem appropriate" or "as we deem necessary", or
   "including but not limited to" when it ends the notice's only list of purposes.
3. Nothing in the same section narrows it to specific uses.

| Counts | Does not count |
| --- | --- |
| "We may use your information for any purpose permitted by law." | "We use your email address to send order confirmations and, if you opt in, our newsletter." |
| "We use your data to process orders and for other business purposes." | "We use cookies to improve our services." Vague, but it names an activity. |

The definition is deliberately narrow, so that it is decidable. Several listed
phrases in one sentence count as one issue.

## R3 criteria

A third-party domain that receives data is covered by the notice if the notice
names the company or service that runs it, or describes it so that only one
company fits. Who runs a domain is taken from the reference descriptions in
the bundle.

A sentence does not cover a company or service, although it names it, if it only
says that it is not used: the company or service as a whole ("We do not use X",
"We no longer use X", "We send X no data"), or its tools of the kind the site in
fact runs ("We do not use Pinterest advertising tools" while a Pinterest
advertising tag runs). A sentence that denies only one purpose ("We do not use X
for advertising") or one kind of data, or says that nothing happens until a
condition is met ("X does not load until you accept"), is not such a denial: it
covers X. So does any other sentence that names the company or service, or
describes it so that only one company fits, without denying it.

| What the notice says about the recipient | R3? |
| --- | --- |
| Names the company or service (for example "Google Analytics", "Meta", "YouTube") | No |
| Describes it so that only one company fits | No |
| Only generic wording from the list below | Yes |
| Names it only in such a denial | Yes |
| Nothing | Yes |

Generic recipient phrases: partners, trusted partners, business partners,
service providers, third parties, vendors, affiliates; partenaires,
fournisseurs de services, tiers. These are a disclosure in form but not in
substance.

## R6 criteria

A consent banner is an R6 finding if any of these holds:

1. **Extra steps.** Accepting is possible on the banner's first screen, but
   rejecting requires opening "Settings", "Manage" or another screen.
2. **No way to reject.** The banner offers only an accept-type option, such as
   "OK" or "Got it".
3. **Different kind of control.** Both options are on the first screen, but the
   accept option is a button and the reject option is only a text link or
   plain text.

Accept options (fixed list): Accept, Accept all, Allow all, Agree, I agree, OK,
Got it; Accepter, Tout accepter, J'accepte.
Reject options (fixed list): Reject, Reject all, Decline, Refuse, Deny,
Only necessary, Necessary only, Continue without accepting; Refuser,
Tout refuser, Continuer sans accepter.

Does not count: both options as buttons on the first screen in different
colours (colour and contrast are out of scope); a close "×" button, unless
labelled as a reject option; no banner at all (not R6, though R4 may apply).
Differences in size, colour or contrast between two buttons are not an R6.
At most one R6 per site.

## Cookies and the issue types

After Reject, only necessary cookies are allowed, whoever sets them.
Necessary cookies are those the site needs to work or the visitor asked for:
sessions, security (for example form protection), load balancing, and storing
the banner choice. Analytics, advertising and social-media cookies are not
necessary. R3
concerns outside companies only: which ones receive data, and whether the
notice names them. The site's own cookies are judged under R4 and R5: if not
necessary, setting one before a choice is R4 and keeping one after Reject is
R5. A cookie that only stores the visitor's banner choice is necessary. A
cookie with no reference description ("No description available") is not
evidence by itself; if the other facts leave it unclear, it is arguable and
not a finding.

## Capture windows

- **Before choice:** requests from page load until just before the click, plus
  cookies present at that moment. Supports R4. A request counts as tracking if
  the service is analytics, advertising or social media, whatever cookies it
  sets.
- **After Reject:** requests made after the click, plus cookies present at the
  end of the visit. Supports R5. A non-essential cookie present at the end is
  R5 even if it was set before the click, because the site could have removed
  it. A non-essential cookie present at the end of the Reject visit is R5 even
  if it was set before the click.
- **After Accept:** requests made after the click, plus cookies present at the
  end. A third party that loads only after Accept is legitimate in itself; this
  visit shows every third party, so each can be checked against the notice (R3)
  and against the notice's claims (R7).

R4 and R5 are separate issues and can both apply to the same cookie or domain.

## One fact, several issue types

If a fact meets two definitions, for example an undisclosed third party that
also receives requests before consent (R3 and R4), report each issue type it
meets.

## Arguable cases are not findings

Every rule above is written to leave no grey area. A case that a reasonable
person could argue either way is not a finding. Where a description could
reasonably identify the company or purpose, the benefit of the doubt goes to
the site.
