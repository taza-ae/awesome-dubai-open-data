# Contributing

Thank you for helping. This list is useful only while every entry has been opened and checked by a person, so the
rules are few and strict.

## What belongs here

- Official data about Dubai or the UAE: portals, datasets, statistics, registers, laws, maps, APIs.
- Global open datasets that really cover the UAE. Say what the coverage is.
- Open-source tools, packages and developer documentation that work on UAE data today.
- Community datasets that name their source and carry the source's real licence.

## What does not

- Paid data with no free official tier, listing portals, brokerages, news sites, blogs and marketing pages.
- Scrapers of private websites, and anything built on personal data.
- Tools that analyse or value property and listings sites: the list is about sources, not commercial analysis.
- Undocumented or private endpoints, even if they happen to answer.
- Dead projects, empty repositories, and copies of official data that hide where the data came from.
- Your own project is welcome if it fits the rules above; say that it is yours in the pull request.

## How to add or change an entry

1. Edit [`data/entries.json`](data/entries.json): one object per entry. Do not edit `README.md`, `sources.csv` or
   `sources.json` by hand: they are generated.
2. Fill every field. The ones people most often get wrong:
   - `description`: one or two plain sentences in your own words: what is in it, the coverage, the years. No
     marketing words. It starts with a capital letter and ends with a full stop.
   - `licence` and `licence_url`: the reuse terms as the source states them, and the page that states them. If the
     source states none, write `No reuse terms stated`.
   - `formats`, `access`: what you can download or call, and what it takes (`nothing`, `free account`, `UAE PASS`,
     `free API key`, `request form`).
   - `script`: `yes` if a plain script can read the data itself, `partly` if only some of it, `no` if the site
     refuses scripts, draws its text in the browser or keeps the data behind a login or captcha. Explain in
     `script_note`.
   - `checked`: the day you opened the page and read it, as `YYYY-MM-DD`.
3. Run:

   ```
   python3 tools/build.py
   python3 -m unittest discover -s tests
   python3 tools/check_links.py --only gone
   ```

4. Open a pull request with one entry per commit if you can, and say in a line how you checked it.

## Reporting a dead or changed link

Open an issue with the form "A link is dead or a source changed". The scheduled check finds addresses that are
gone; it cannot see a page that still opens but no longer holds the data, so reports from readers matter.

## Style

- Entries inside a section are in alphabetical order.
- Use the source's own name, as it writes it.
- British or American spelling are both fine; be consistent inside one entry.
- No superlatives, no opinions about publishers, no names of private persons.

By contributing you agree that your contribution is published under the licence of this repository
([CC BY 4.0](LICENSE.md)) and that you follow the [code of conduct](CODE_OF_CONDUCT.md).
