"""Home page."""

# cSpell: ignore emsp
# pyright: reportUnknownMemberType=false, reportUnknownArgumentType=false
from __future__ import annotations

import contextlib

import dash_bootstrap_components as dbc  # type: ignore[import-untyped]  # pyright: ignore[reportMissingTypeStubs]
from dash import dcc, exceptions, html, register_page  # pyright: ignore[reportUnknownVariableType]
from msl.equipment_webapp.config import cfg

with contextlib.suppress(exceptions.PageError):  # required when running tests
    register_page(__name__, path="/", name="Home", title=f"{cfg.nmi} | Home")  # type: ignore[no-untyped-call]

assets_help = """
##### Find equipment that is a capital asset

Select the register(s) of the team(s) that you are interested in displaying assets for.

You can also pre-populate the fields in the URL. This allows you to bookmark a
URL with custom settings, for example,

specify a `team`,
  - <a href="/assets?team=Light">/assets?team=Light</a>

specify the `sync` parameter (a *checked* value can be one of `1`, `on`, `yes` or `true`),
  - <a href="/assets?sync=true">/assets?sync=true</a>

specify multiple `team`s by repeating the `team=value` pair (each `team=value` pair is separated by the `&` character),
  - <a href="/assets?team=Light&team=Length">/assets?team=Light&team=Length</a>
"""

maintenance_help = """
##### Find equipment that has planned maintenance

Select the register(s) of the team(s) that you are interested in and specify the
number of months in the future to check if a maintenance task is due.

You can also pre-populate the fields in the URL. This allows you to bookmark a
URL with custom settings, for example,

specify a `team`,
  - <a href="/maintenance?team=Light">/maintenance?team=Light</a>

specify a `team` and the `months` parameter (each `name=value` pair is separated by the `&` character),
  - <a href="/maintenance?team=Light&months=1">/maintenance?team=Light&months=1</a>

specify the `sync` parameter (a *checked* value can be one of `1`, `on`, `yes` or `true`),
  - <a href="/maintenance?sync=true">/maintenance?sync=true</a>

specify multiple `team`s by repeating the `team=value` pair.
  - <a href="/maintenance?team=Light&team=Length">/maintenance?team=Light&team=Length</a>
"""

recalibrations_help = """
##### Find equipment that needs to be recalibrated

Select the register(s) of the team(s) that you are interested in and specify the
number of months in the future to check if a recalibration is due. Equipment that
is flagged as needing a recalibration satisfies the following criteria:

* the *traceable* value is `true`, and
* the *status* value is `Active`, and
* a *measurand* has a non-zero `calibrationInterval`, and
* a *component* has no *report* or *performanceCheck* elements (the equipment is uncalibrated), or
* the date in the latest *report* or *performanceCheck* indicates that a recalibration is due
  within the specified months.

You can also pre-populate the fields in the URL. This allows you to bookmark a
URL with custom settings, for example,

specify a `team`,
  - <a href="/recalibrations?team=Light">/recalibrations?team=Light</a>

specify a `team` and the `months` parameter (each `name=value` pair is separated by the `&` character),
  - <a href="/recalibrations?team=Light&months=12">/recalibrations?team=Light&months=12</a>

specify the `sync` parameter (a *checked* value can be one of `1`, `on`, `yes` or `true`),
  - <a href="/recalibrations?sync=true">/recalibrations?sync=true</a>

specify multiple `team`s by repeating the `team=value` pair.
  - <a href="/recalibrations?team=Light&team=Length">/recalibrations?team=Light&team=Length</a>
"""

search_help = """
##### Search for equipment

Select the register(s) of the team(s) that you are interested in and enter text to search for.
The values in an equipment register that are included in the search are specified
[here](https://mslnz.github.io/msl-equipment/dev/schema/register/#msl.equipment.schema.Register.find).
The search text supports a [regular-expression pattern](https://regexr.com/).

You can also pre-populate the fields in the URL. This allows you to bookmark a
URL with custom settings, for example,

specify a `team`,
  - <a href="/search?team=Light">/search?team=Light</a>

specify a `team` and the `text` parameter (each `name=value` pair is separated by the `&` character),
  - <a href="/search?team=Light&text=laser">/search?team=Light&text=laser</a>

specify `text` to search for equipment that is either a `Hygrometer` or a `Barometer`
&mdash; where the URL escape character `%7C` is used as a replacement for the regular-expression
character `|`, which means *OR*,
  - <a href="/search?team=Length&text=Hygrometer%7CBarometer">/search?team=Length&text=Hygrometer%7CBarometer</a>

specify `text` to return all equipment by specifying the `.` (a dot) character &mdash; which is a
regular-expression pattern that matches any character (except for line terminators),
  - <a href="/search?team=Length&text=.">/search?team=Length&text=.</a>

specify the `sync` and `ignoreCase` parameters (a *checked* value can be one of `1`, `on`, `yes` or `true`),
  - <a href="/search?sync=true&ignoreCase=false">/search?sync=true&ignoreCase=false</a>

specify multiple `team`s by repeating the `team=value` pair.
  - <a href="/search?team=Light&team=Length">/search?team=Light&team=Length</a>
"""

pdf_help = """
##### Create a PDF/A document

Upload a $\\LaTeX$, Microsoft Word/Excel, OpenDocument Text/Spreadsheet or PDF file to convert it to the PDF/A
format with embedded files and [XMP metadata](https://en.wikipedia.org/wiki/Extensible_Metadata_Platform).
After the PDF/A document is produced, the [veraPDF](https://verapdf.org/) tool verifies that it conforms
to a PDF/A standard, the SHA-256 checksum and the conformance level of the PDF/A document is displayed, and the
PDF/A document is available to download.

When converting a Microsoft Word/Excel, OpenDocument Text/Spreadsheet or PDF document all extra files that are uploaded
are embedded in the PDF/A file, except if the filename is `metadata.json`. If a `metadata.json` file is uploaded,
the content of the file creates [XMP metadata](https://en.wikipedia.org/wiki/Extensible_Metadata_Platform).
This file consists of a [JSON](https://www.json.org/) object that may contain the following data,

| Name     | &emsp; Data Type                    | Description                                                         |
| :------- | :---------------------------------- | :------------------------------------------------------------------ |
| title    | &emsp; `String`                     | The title of the document                                           |
| authors  | &emsp; `List[String]`               | A list of authors (must be a list even if there is only one author) |
| keywords | &emsp; `Map[String, String]` &emsp; | A collection of name-value pairs to use as keywords                 |
<br>

for example,
```json
{
    "title": "A report on the calibration of a type-N male open, serial number: 54673",
    "authors": ["Measurement Standards Laboratory of New Zealand"],
    "keywords": {
        "Document": "Calibration Report",
        "Issued Date": "24/10/2026",
        "Year": "2026",
        "Section": "Electrical",
        "Section Report Number": "S2456"
    }
}
```

When converting a $\\LaTeX$ document, all uploaded files are saved to the same temporary directory
before running `pdflatex`. As such, when a $\\LaTeX$ document is compiled, all file references must
be to files in the same directory. If you prefer to retain a subdirectory structure, you must use
the [API](api/docs#/Report%20Generation/pdf_api_pdf_post). The $\\LaTeX$ document must specify which
of the extra files that are uploaded are to be embedded in the PDF/A file and which files (if any)
are required (but missing) for the build process. Typically, you would only upload extra files that
are to be embedded in the PDF/A file, as the build requirements *should* already be available on
the computer running the web server.
"""


def layout(**_: str) -> html.Div:
    """Dynamically serve the layout when the page is loaded.

    All query parameters that are specified are silently ignored.
    """
    return html.Div(
        [
            html.H3(
                "Manage information about equipment",
                style={"margin": 25},
            ),
            dbc.Accordion(
                [
                    dbc.AccordionItem(
                        dcc.Markdown(assets_help, dangerously_allow_html=True),
                        title="Assets",
                    ),
                    dbc.AccordionItem(
                        dcc.Markdown(maintenance_help, dangerously_allow_html=True),
                        title="Maintenance",
                    ),
                    dbc.AccordionItem(
                        dcc.Markdown(recalibrations_help, dangerously_allow_html=True),
                        title="Recalibrations",
                    ),
                    dbc.AccordionItem(
                        dcc.Markdown(search_help, dangerously_allow_html=True),
                        title="Search",
                    ),
                    dbc.AccordionItem(
                        dcc.Markdown(pdf_help, dangerously_allow_html=True, mathjax=True),
                        title="PDF/A",
                    ),
                ],
                flush=True,
                start_collapsed=True,
            ),
        ]
    )
