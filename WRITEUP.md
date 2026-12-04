# Writeup

## Matching approach

**Scrape.** The scraper crawls the whole site instead of only paging through the directory. The
directory says 34 communities and the homepage says 35. The 35th (Bellhaven Meadows of Findlay, a
2026 acquisition) is linked only from the homepage, so a directory-only scraper would miss it.
Community pages are parsed by their visible labels (Address, Care Offerings...), not CSS classes.

**Match.** The physical address is the facility's identity; names are only evidence.
- Gate on state, then compare normalized streets (`Pk` = `Pike`, `NW` = `Northwest`, `Rd` = `Road`).
  Same street + same city or ZIP = same facility, whatever the CRM calls it.
- A different street number in the same city vetoes the match, even when names are similar. That
  keeps "Union Square Senior Living" (240 Market St, Juniper Point) separate from "Bellhaven at
  Union Square" (118 Union Square Dr). It also keeps "Bellhaven of New Carlisle, OH" separate from
  "Bellhaven of Carlisle, PA", and Colorado's "Amberly Manor" separate from Hudson, OH's.
- Name comparison only decides whether a rename is needed. Cosmetic differences (`&`/`and`,
  `Centre`/`Center`, `of`/`at`) are not renames.

**Classify.** Each community becomes one of: confident match; match needing a fix (rename and/or
re-parent); a group of duplicate records; missing from the CRM. Every CRM account under the
Bellhaven parent that matched nothing is checked for a sale (another operator's record at the
same address) and otherwise flagged.

Result on the sandbox: 18 confident matches, 7 accounts to fix, 2 changes of ownership,
7 duplicates, 4 new accounts, and 3 accounts that are no longer on the website (1 sold, 2 flagged).

## Choices worth explaining

- **Duplicates.** There is no merge or delete, so the losing copy gets `duplicate_of_account` =
  survivor and `status = Inactive`, plus a note with the evidence. The survivor rule is explicit
  and ordered:
  1. already under the correct parent
  2. Active
  3. no open-AR billing lock
  4. best agreement with the website
  5. most contacts
  6. most revenue
  7. most complete record
  8. lowest id

  Kettering had three records at one address, all with no revenue and no contacts, so the
  tie-break decided. The survivor was renamed and re-parented; the other two were retired.
- **Billing SOP.** The rule applies whenever an account needs a different parent.
  - Tiffin ($84k revenue / $12.4k AR) and Marietta ($51k / $3.8k): old account left untouched,
    new account created under Bellhaven, `chow_current_account` set on the old one.
  - Lima ($47k revenue, $0 AR) and Findlay ($22k, $0): re-parented directly.
  - Duplicates whose old operator record had AR would have been CHOW-linked instead of retired.
    That didn't occur here.
- **Sold facility.** Bellhaven of Sandusky is gone from the website, and Millstone Care of
  Sandusky sits at the same address under Millstone Health Partners. Sandusky has $130k revenue
  and $5.2k AR, so it is CHOW-linked to the existing Millstone account rather than re-parented or
  duplicated, and no second account is created.
- **Orphans without evidence** (Alliance, Coldwater) are set to `Needs Review` with a note, and
  the parent is left alone. Closed vs. sold changes the right action, and a rep should confirm.
- **Re-runs.** Every proposal has a deterministic key derived from what it would change. Decided
  keys are never re-queued. Changed facts produce a new key and therefore a new decision. Writes
  re-check preconditions, are verified by reading back, and resume safely after a crash.

## How I used AI tools

[EDIT TO MATCH WHAT YOU ACTUALLY DID. A truthful draft:]
I used Claude as a pair programmer throughout. It read the website and the CRM browser with me
and flagged the data traps: the homepage-only community, three records at one address, and
look-alike names at different addresses. It drafted the scraper, matcher, review app and a
27-test suite that runs against a local mock of the site and API. I directed the requirements,
checked the proposed matches against the site and CRM myself, ran the pipeline against the
sandbox, and made every approve/reject decision in the review app. The pipeline itself makes no
LLM calls; it's deterministic Python with no dependencies.

## What I'd build next

1. Create the website's administrator as a CRM contact on new accounts, and flag when it changes.
2. A "possible match, address differs" card, so a stale CRM street doesn't turn into a
   create + orphan pair.
3. Run it for every parent company: a config per operator (site URL, parent account, parser hints).
4. Move the ledger to a shared database, add reviewer SSO, and send a Slack digest of new proposals.
5. Change history per account (who / when / why) surfaced in the CRM note or a custom field, plus one-click undo.

## Time spent

[Your honest number here]
