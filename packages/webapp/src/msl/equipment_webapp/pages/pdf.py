"""PDF/A page."""

# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false
from __future__ import annotations

import base64
import contextlib
import json
from datetime import date
from typing import TYPE_CHECKING

import dash_bootstrap_components as dbc  # type: ignore[import-untyped]  # pyright: ignore[reportMissingTypeStubs]
from dash import Input, Output, State, callback, ctx, dcc, exceptions, html, no_update, register_page, set_props
from msl.equipment_webapp import utils
from msl.equipment_webapp.config import cfg

if TYPE_CHECKING:
    from typing import Any

    from dash.development.base_component import Component
    from msl.equipment_webapp.typing import Scope


with contextlib.suppress(exceptions.PageError):  # required when running tests
    register_page(__name__, name="PDF/A", title=f"{cfg.nmi} | PDF/A")  # type: ignore[no-untyped-call]


def layout(**_: str) -> Component:
    """Dynamically serve the layout when the page is opened.

    All query parameters that are specified are silently ignored.
    """
    c: Component = dbc.Container(
        [
            dcc.Store(id="pdf-document", storage_type="memory"),
            dcc.Store(id="pdf-extra", storage_type="memory"),
            dcc.Store(id="pdf-scope", storage_type="memory", data=utils.get_scope()),  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
            dbc.Row(
                [
                    dbc.Col(
                        [
                            dcc.Markdown(
                                "## Upload a $\\LaTeX$, Microsoft Word/Excel, OpenDocument Text/Spreadsheet or PDF document",  # noqa: E501
                                mathjax=True,
                                className="text-center my-4",
                            ),
                            dcc.Upload(
                                html.Div(
                                    [
                                        html.P(
                                            [
                                                html.I(
                                                    className="bi bi-cloud-arrow-up fs-1 mx-3 text-primary align-middle"
                                                ),
                                                "Drag & Drop or ",
                                                html.A("Select a File", href="#", className="alert-link"),
                                            ],
                                            className="mb-0",
                                        ),
                                    ]
                                ),
                                id="pdf-upload-document",
                                className="border-primary bg-light p-2 shadow-sm text-center webapp-upload",
                                multiple=False,
                            ),
                            html.Div(id="pdf-upload-document-status", className="mt-3"),
                        ],
                        width={"size": 8, "offset": 2},
                    )
                ]
            ),
            html.Hr(),
            dbc.Row(
                [
                    dbc.Col(
                        [
                            dcc.Markdown(
                                "## Upload attachments (and missing $\\LaTeX$ files)",
                                mathjax=True,
                                className="text-center my-4",
                            ),
                            dcc.Upload(
                                html.Div(
                                    [
                                        html.P(
                                            [
                                                html.I(
                                                    className="bi bi-cloud-arrow-up fs-1 mx-3 text-primary align-middle"
                                                ),
                                                "Drag & Drop or ",
                                                html.A("Select Files", href="#", className="alert-link"),
                                            ],
                                            className="mb-0",
                                        ),
                                    ]
                                ),
                                id="pdf-upload-extra",
                                className="border-primary bg-light p-2 shadow-sm text-center webapp-upload",
                                multiple=True,
                            ),
                            html.Div(id="pdf-upload-extra-status", className="mt-3"),
                        ],
                        width={"size": 8, "offset": 2},
                    ),
                    dbc.Col(
                        [
                            dbc.Button(
                                [html.I(className="bi bi-trash3 me-2"), "Clear"],
                                id="pdf-clear-button",
                                color="secondary",
                                className="mt-4",
                                n_clicks=0,
                            ),
                            dbc.Tooltip(
                                "Remove all attachments",
                                target="pdf-clear-button",
                                trigger="hover",
                            ),
                            dbc.Button(
                                [html.I(className="bi bi-file-earmark-text me-2"), "Metadata"],
                                id="pdf-metadata-button",
                                color="secondary",
                                className="mt-4",
                                n_clicks=0,
                            ),
                            dbc.Modal(
                                [
                                    dbc.ModalHeader(
                                        [
                                            dbc.ModalTitle("Manually create the\u00a0"),  # \u00a0 = no-break space
                                            dbc.ModalTitle(html.I("metadata.json")),
                                            dbc.ModalTitle("\u00a0file"),
                                        ],
                                        close_button=False,
                                    ),
                                    dbc.ModalBody(
                                        [
                                            dbc.FormFloating(
                                                [
                                                    dbc.Input(
                                                        id="pdf-metadata-title",
                                                        type="text",
                                                        placeholder="Title",
                                                    ),
                                                    dbc.Label("Title:", html_for="pdf-metadata-title"),
                                                    dbc.FormFeedback("Must specify a Title", type="invalid"),
                                                ],
                                                className="mb-2",
                                            ),
                                            dbc.FormFloating(
                                                [
                                                    dbc.Textarea(
                                                        id="pdf-metadata-authors",
                                                        placeholder="Authors (one per line)",
                                                        style={"minHeight": "100px"},
                                                    ),
                                                    dbc.Label(
                                                        "Authors (one per line):",
                                                        html_for="pdf-metadata-authors",
                                                    ),
                                                    dbc.FormFeedback("Must specify an Author", type="invalid"),
                                                ],
                                                className="mb-2",
                                            ),
                                            dbc.FormFloating(
                                                [
                                                    dbc.Select(
                                                        options=cfg.xmp_metadata.documents,
                                                        id="pdf-metadata-document",
                                                    ),
                                                    dbc.Label("Document:", html_for="pdf-metadata-document"),
                                                    dbc.FormFeedback("Must specify a Document", type="invalid"),
                                                ],
                                                className="mb-2",
                                            ),
                                            dbc.FormFloating(
                                                [
                                                    dbc.Input(
                                                        id="pdf-metadata-date",
                                                        type="date",
                                                        value=date.today().isoformat(),  # noqa: DTZ011
                                                    ),
                                                    dbc.Label("Issued Date:", html_for="pdf-metadata-date"),
                                                    dbc.FormFeedback("Must select a Date", type="invalid"),
                                                ],
                                                className="mb-2",
                                            ),
                                            dbc.FormFloating(
                                                [
                                                    dbc.Select(
                                                        options=cfg.xmp_metadata.sections,
                                                        id="pdf-metadata-section",
                                                    ),
                                                    dbc.Label("Section:", html_for="pdf-metadata-section"),
                                                    dbc.FormFeedback("Must select a Section", type="invalid"),
                                                ],
                                                className="mb-2",
                                            ),
                                            dbc.FormFloating(
                                                [
                                                    dbc.Input(
                                                        id="pdf-metadata-section-report-number",
                                                        type="text",
                                                        placeholder="Enter report number",
                                                    ),
                                                    dbc.Label(
                                                        "Section Report Number:",
                                                        html_for="pdf-metadata-section-report-number",
                                                    ),
                                                    dbc.FormFeedback("Must specify a Number", type="invalid"),
                                                ],
                                                className="mb-2",
                                            ),
                                        ],
                                        id="pdf-metadata-modal-body",
                                    ),
                                    dbc.ModalFooter(
                                        [
                                            dbc.Button(
                                                "Create",
                                                id="pdf-metadata-create-button",
                                                color="primary",
                                                n_clicks=0,
                                            ),
                                            dbc.Button(
                                                "Cancel",
                                                id="pdf-metadata-cancel-button",
                                                color="secondary",
                                                n_clicks=0,
                                            ),
                                        ]
                                    ),
                                ],
                                id="pdf-metadata-modal",
                                is_open=False,
                                size="lg",
                                backdrop="static",  # Prevents closing when clicking outside the Modal
                            ),
                            dbc.Tooltip(
                                "Create metadata.json file",
                                target="pdf-metadata-button",
                                trigger="hover",
                            ),
                        ]
                    ),
                ]
            ),
            html.Hr(),
            dbc.Row(
                dbc.Col(
                    [
                        html.Div(
                            [
                                dbc.Button(
                                    [html.I(className="bi bi-file-earmark-pdf me-2"), "Convert"],
                                    id="pdf-convert-button",
                                    className="w-100 fs-3",
                                ),
                                dbc.Spinner(
                                    html.Div(id="pdf-spinner"),
                                    color="secondary",
                                    spinner_style={
                                        "width": "5rem",
                                        "height": "5rem",
                                        "position": "relative",
                                        "top": "-27px",
                                    },
                                ),
                                dcc.Download(id="pdf-download"),
                                html.Div(id="pdf-convert-status", className="mt-3"),
                            ]
                        ),
                    ],
                    width={"size": 8, "offset": 2},
                ),
                style={"marginBottom": 100},
            ),
        ],
        fluid=True,
    )
    return c


@callback(
    Output("pdf-document", "data"),
    Output("pdf-upload-document-status", "children"),
    Input("pdf-upload-document", "contents"),
    State("pdf-upload-document", "filename"),
    prevent_initial_call=True,
)
def upload_document(content: str, filename: str) -> tuple[list[str], Component]:
    """Get the content of a LaTeX, Microsoft Word/Excel, OpenDocument Text/Spreadsheet or PDF document.

    Args:
        content: The mime type and file data (base64 encoded) separated by a `,`.
        filename: The name of the uploaded file.

    Returns:
        The `[original filename, file content as base64]` and `dbc.Alert`.
    """
    if not filename.endswith(utils.CONVERT_EXTENSIONS):
        alert = dbc.Alert(
            f"Unsupported file extension. Must be one of: {' '.join(utils.CONVERT_EXTENSIONS)}.",
            color="danger",
            className="text-center",
        )
        return [], alert

    _, b64_string = content.split(",", maxsplit=1)
    alert = dbc.Alert(filename, color="success", className="text-center")
    return [filename, b64_string], alert


@callback(
    Output("pdf-extra", "data"),
    Output("pdf-upload-extra-status", "children"),
    Input("pdf-upload-extra", "contents"),
    State("pdf-upload-extra", "filename"),
    State("pdf-extra", "data"),
    prevent_initial_call=True,
)
def upload_extra(
    contents: list[str], filenames: list[str], extra: dict[str, str] | None
) -> tuple[dict[str, str], Component]:
    """Read the contents of the attachment files.

    Args:
        contents: The file content (base64 encoded) for each file.
        filenames: The filenames of each file.
        extra: The extra files that have already been uploaded.
            A mapping between the uploaded filename and the file content (base64 encoded).

    Returns:
        The `extra` updated to include the newly uploaded files and `dbc.Alert`.
    """
    if extra is None:
        extra = {}

    for content, filename in zip(contents, filenames):
        _, b64_string = content.split(",", maxsplit=1)
        extra[filename] = b64_string

    return extra, create_extra_alert(extra)


@callback(
    Output("pdf-extra", "data"),
    Input("pdf-clear-button", "n_clicks"),
)
async def clear_extra(_n_clicks: int) -> dict[str, str]:
    """Clear all extra files.

    Args:
        _n_clicks: Ignored. The number of times the `pdf-clear-button` has been clicked.

    Returns:
        An empty `dict`.
    """
    # Dash raised exceptions when Output("upload-document-status", "children") was defined as a callback argument
    # Using set_props is a workaround
    _ = set_props("pdf-upload-extra-status", {"children": None})
    await utils.process_events()
    return {}


@callback(
    Output("pdf-download", "data"),
    Output("pdf-convert-status", "children"),
    Output("pdf-spinner", "children"),
    Input("pdf-convert-button", "n_clicks"),
    State("pdf-document", "data"),
    State("pdf-extra", "data"),
    State("pdf-scope", "data"),
    running=[
        (Output("pdf-convert-button", "disabled"), True, False),
        (Output("pdf-convert-status", "children"), None, None),
    ],
    prevent_initial_call=True,
    persistent=True,
)
async def convert(  # type: ignore[misc]
    _n_clicks: int, document: list[str] | None, extra: dict[str, str] | None, scope: Scope
) -> tuple[Any, Component, None]:
    """Convert the uploaded files to a PDF.

    Args:
        _n_clicks: Ignored. The number of times the `pdf-convert-button` has been clicked.
        document: The LaTeX, Microsoft Word/Excel, OpenDocument Text/Spreadsheet or PDF document to convert.
            The first item is the filename of the original file and the second item is the file
            content (base64 encoded).
        extra: The extra files required to convert the `document` to PDF.
            A mapping between the uploaded filename and the file content (base64 encoded).
        scope: Information about the request.

    Returns:
        The information for the web browser to download the PDF file (or `no_update`),
            a `dbc.Alert` component describing the outcome of the conversion and
            `None` to tell the `dcc.Loading` animation to stop.
    """
    if not document:
        alert = dbc.Alert(
            dcc.Markdown(
                "Must upload a $\\LaTeX$, Microsoft Word/Excel, OpenDocument Text/Spreadsheet or PDF document.",
                mathjax=True,
            ),
            color="danger",
            duration=4000,
            className="text-center",
        )
        return no_update, alert, None

    filename, b64_string = document
    _ = utils.log_and_href(scope, href=f"/pdf/{filename}", method="POST")

    if extra is None:
        extra = {}

    pdf, error = await utils.convert_to_pdf(
        filename,
        content=base64.b64decode(b64_string),
        extra={k: base64.b64decode(v) for k, v in extra.items()},
    )

    if error:
        child = dcc.Markdown(error) if error.endswith("```") else html.Pre(error)
        alert = dbc.Alert(child, color="danger")
        return no_update, alert, None

    reply = {
        "content": base64.b64encode(pdf["content"]).decode(),
        "filename": pdf["path"].name,
        "type": pdf["mime_type"],
        "base64": True,
    }

    alert = dbc.Alert(
        [
            html.B(html.I("Conformance: ")),
            pdf["conformance"],
            html.Br(),
            html.B(html.I("SHA-256: ")),
            pdf["checksum"],
        ],
        color="success",
        className="text-center",
    )

    return reply, alert, None


@callback(
    Output("pdf-metadata-modal", "is_open"),
    Output("pdf-metadata-title", "invalid"),
    Output("pdf-metadata-authors", "invalid"),
    Output("pdf-metadata-document", "invalid"),
    Output("pdf-metadata-date", "invalid"),
    Output("pdf-metadata-section", "invalid"),
    Output("pdf-metadata-section-report-number", "invalid"),
    Output("pdf-extra", "data"),
    Output("pdf-upload-extra-status", "children"),
    Input("pdf-metadata-button", "n_clicks"),
    Input("pdf-metadata-create-button", "n_clicks"),
    Input("pdf-metadata-cancel-button", "n_clicks"),
    State("pdf-metadata-title", "value"),
    State("pdf-metadata-authors", "value"),
    State("pdf-metadata-document", "value"),
    State("pdf-metadata-date", "value"),
    State("pdf-metadata-section", "value"),
    State("pdf-metadata-section-report-number", "value"),
    State("pdf-extra", "data"),
    prevent_initial_call=True,
)
def metadata_modal(  # noqa: PLR0913, PLR0917
    _n_clicks: int,
    _create_n_clicks: int,
    _cancel_n_clicks: int,
    title: str | None,
    authors: str | None,
    document: str | None,
    issued_date: str,
    section: str | None,
    report_number: str | None,
    extra: dict[str, str] | None,
    triggered_id: str | None = None,
) -> tuple[bool, bool, bool, bool, bool, bool, bool, dict[str, str], Component | None]:
    """Handle a button click for the metadata modal.

    Args:
        _n_clicks: Number of times the Metadata button was clicked. Value ignored.
        _create_n_clicks: Number of times the Create button was clicked. Value ignored.
        _cancel_n_clicks: Number of times the Cancel button was clicked. Value ignored.
        title: The title of the document.
        authors: The authors. Each author is separated by a newline character.
        document: The type of document.
        issued_date: The issued date in the YYYY-MM-DD format or an empty string if the Input was cleared.
        section: The section that issued the report.
        report_number: The report number.
        extra: The extra files that have already been uploaded.
            A mapping between the uploaded filename and the file content (base64 encoded).
        triggered_id: The ID of the button that triggered this callback.
            Only used when running the tests.

    Returns:
        Whether the modal should be visible, if the title is empty, if the authors is empty,
            if the document field has not been selected, if the section field has not been selected,
            if the report number is empty, the updated `extra` mapping and an `dbc.Alert` Component or `None`.
    """
    alert: Component | None = None
    if extra is None:
        extra = {}

    if triggered_id is None:  # pragma: no branch
        triggered_id = str(ctx.triggered_id)

    if triggered_id == "pdf-metadata-button":
        return True, False, False, False, False, False, False, extra, alert

    if triggered_id == "pdf-metadata-create-button":
        # create metadata.json and add to extras
        title = (title or "").strip()
        author_list = [a for a in (authors or "").strip().splitlines() if a]
        document = (document or "").strip()
        section = (section or "").strip()
        report_number = (report_number or "").strip()

        if not all([title, author_list, document, issued_date, section, report_number]):
            return (
                True,  # Modal remains visible
                len(title) == 0,
                len(author_list) == 0,
                len(document) == 0,
                len(issued_date) == 0,
                len(section) == 0,
                len(report_number) == 0,
                extra,
                alert,
            )

        issued = date.fromisoformat(issued_date)

        metadata = {
            "title": title,
            "authors": author_list,
            "keywords": {
                "Document": document,
                "Issued Date": issued.strftime(cfg.xmp_metadata.date_format),
                "Year": str(issued.year),
                "Section": section,
                "Section Report Number": report_number,
            },
        }

        extra["metadata.json"] = base64.b64encode(json.dumps(metadata).encode()).decode()
        alert = create_extra_alert(extra)

    return False, False, False, False, False, False, False, extra, alert


def create_extra_alert(extra: dict[str, str]) -> Component:
    """Create a `dbc.Alert` for the `extra` files that have been uploaded.

    Args:
        extra: The extra files that have been uploaded.
            A mapping between the uploaded filename and the file content (base64 encoded).

    Returns:
        A `dbc.Alert` component.
    """
    message = [item for filename in extra for item in (filename, html.Br())]
    alert: Component = dbc.Alert(message[:-1], color="success", className="text-center")
    return alert
