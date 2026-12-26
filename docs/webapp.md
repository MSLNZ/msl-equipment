# Web Application

The web application runs a server on a computer which allows people to interact with equipment registers via a web browser from any computer that is on the same network. Only the computer that runs the server must have access to the equipment registers of each team. That access could either be through a shared network drive or by cloning a repository.

The web application has pages for viewing equipment that

* is a capital expenditure,
* requires maintenance or recalibration,
* matches a specified search pattern,

and it can generate PDF/A documents.

The web application also provides an Application Programming Interface (API) that can be invoked through custom software (via the HTTP methods GET and POST) to extract information from equipment registers or to generate a PDF/A document.

## Install {: #webapp-install }

<!--
`msl-equipment-webapp` is available on [PyPI](https://pypi.org/project/msl-equipment-webapp/) and can be installed with a variety of Python package managers.

=== "pip"
    ```console
    pip install msl-equipment-webapp
    ```

=== "pipx"
    ```console
    pipx install msl-equipment-webapp
    ```

=== "uv"
    ```console
    uv tool install msl-equipment-webapp
    ```
-->

`msl-equipment-webapp` is currently only available for installation from source. It can be installed using a variety of package managers.

=== "pip"
    ```console
     pip install msl-equipment-webapp@git+https://github.com/MSLNZ/msl-equipment#subdirectory=packages/webapp
    ```

=== "pipx"
    ```console
    pipx install msl-equipment-webapp@git+https://github.com/MSLNZ/msl-equipment#subdirectory=packages/webapp
    ```

=== "uv"
    ```console
    uv tool install msl-equipment-webapp@git+https://github.com/MSLNZ/msl-equipment#subdirectory=packages/webapp
    ```

This will install a command-line tool to run the web application.

### Dependencies {: #webapp-dependencies }

The Python packages that are required to run the web application are automatically installed, but there are non-Python dependencies that may be required on the computer that runs the server.

The web application provides the option to convert a $\LaTeX$, Microsoft Word/Excel and OpenDocument Text/Spreadsheet file to the PDF/A format, to add attachments to an existing PDF file and the option to sync equipment registers that are cloned from a repository. As such, the following additional executables should be available on the computer that runs the web application, if that feature is to be supported.

* [git](https://git-scm.com/) &mdash; For syncing an equipment register with its repository.

=== "Windows"
    ```console
    winget install --id Git.Git
    ```

=== "Debian/Ubuntu"
    ```console
    sudo apt install git
    ```

=== "macOS"
    ```console
    brew install git
    ```

* [Microsoft 365](https://www.microsoft.com/en/microsoft-365/microsoft-office) &mdash; To convert Microsoft Word/Excel documents to PDF/A. To enable the *PDF/A compliant* feature, open an Excel file and go to **File > Export > Create PDF/XPS Document**, click the *Options* button, enable the *PDF/A compliant* feature click *OK* and finally click *Publish*. Excel saves the *PDF/A compliant* state for future PDF exports. The Word API has an argument to set this value when a Word file is exported so you should not need to repeat these steps for a Word document.

    [![PDFCompliant](assets/images/Excel-PDF-A-compliant.gif)](assets/images/Excel-PDF-A-compliant.gif){ target="_blank" rel="noopener noreferrer" }

* [LibreOffice](https://www.libreoffice.org/) &mdash; To convert an OpenDocument Text/Spreadsheet document to PDF/A. LibreOffice 7.6 or newer is required to export to the PDF/A format. To enable this feature, open a LibreOffice Text document and go to **Tools > Options...**, click *Advanced* and then click on the *Open Expert Configuration* button. Search for the `SelectPdfVersion` property and set the value to `3`.

    [![SelectPdfVersion](assets/images/LibreOffice-SelectPdfVersion-3.gif)](assets/images/LibreOffice-SelectPdfVersion-3.gif){ target="_blank" rel="noopener noreferrer" }

* `pdflatex` &mdash; To convert $\LaTeX$ documents to PDF/A. You may prefer to install [MiKTeX](https://miktex.org/download) on a non-Windows operating system. A benefit of MiKTeX is that it can be configured to automatically install missing packages that may be required to build a $\LaTeX$ document. The web application only requires the `pdflatex` executable to be available, it does not manage a TeX distribution for you.

=== "Windows"
    ```console
    winget install --id MiKTeX.MiKTeX
    ```

=== "Debian/Ubuntu"
    ```console
    sudo apt install texlive-latex-extra
    ```

=== "macOS"
    ```console
    brew install --cask basictex
    ```

* [veraPDF](https://verapdf.org/software/) &mdash; For validating PDF/A documents. See [here](https://docs.verapdf.org/install/) for install instructions.

* [java](https://www.java.com/en/) &mdash; Required to run the `veraPDF` tool. The `java` runtime executable must be available from your terminal (i.e., running `java -version` should return the version of java)

=== "Windows"
    ```console
    winget install --id Oracle.JDK.25
    ```

=== "Debian/Ubuntu"
    ```console
    sudo apt install default-jre
    ```

=== "macOS"
    ```console
    brew install openjdk
    ```

## Usage {: #webapp-usage }

Typical usage involves passing the path to a [configuration file][webapp-configuration] as an argument to the executable.

```console
msl-equipment-webapp path/to/config.json
```

There are a few command-line options that can override values defined in the configuration file. Run the `--help` command to see what options are supported.

```console
msl-equipment-webapp --help
```

## Configuration File {: #webapp-configuration }

The configuration file uses the [JSON](https://www.json.org/json-en.html) format. The following shows an example configuration file that defines every possible name-value pair that can be customised for your requirements; however, every name-value pair is optional and does not need to be defined in your JSON file. If a name-value pair is omitted, the default value is used for the web application.

```json
{
  "excelapp": "Excel.Application", // (1)!
  "git": "git", // (2)!
  "host": "0.0.0.0", // (3)!
  "libreoffice": "libreoffice", // (4)!
  "navbar": { // (5)!
    "colour": "dark", // (6)!
    "dark": true, // (7)!
    "logo": { // (8)!
      "height": 50, // (9)!
      "margin_left": 5, // (10)!
      "margin_right": 25, // (11)!
      "src": "https://www.measurement.govt.nz/assets/msl-footer-logo.png" // (12)!
    }
  },
  "nmi": "MSL", // (13)!
  "pdflatex": "pdflatex", // (14)!
  "port": 17025, // (15)!
  "price": { // (16)!
    "format": ",.2f", // (17)!
    "decimal": ".", // (18)!
    "thousands": ",", // (19)!
    "grouping": [3], // (20)!
    "currency": { // (21)!
      "prefix": "", // (22)!
      "suffix": "" // (23)!
    }
  },
  "registers": [ // (24)!
    "~/repos/Length-register",
    "path/to/Mass/register",
    "//192.168.1.2/Time/register"
  ],
  "set_props_delay": 0.01, // (25)!
  "sha256_validation": { // (26)!
    "Length": { // (27)!
      "skip": true, // (28)!
      "roots": [] // (29)!
    },
    "Time": {
      "skip": false,
      "roots": ["//192.168.1.2/Time/data-files"]
    }
  },
  "static": "static", // (30)!
  "theme": "simplex", // (31)!
  "verapdf": "verapdf", // (32)!
  "verapdf_profiles": ["PDF/A-3a", "PDF/A-3b", "PDF/A-3u"], // (33)!
  "wordapp": "Word.Application", // (34)!
  "xmp_metadata": { // (35)!
    "date_format": "%d/%m/%Y", // (36)!
    "documents": [ // (37)!
      "Calibration Report",
      "Technical Guide",
      "Technical Procedure",
      "Technical Report"
    ],
    "sections": [ // (38)!
        "Electrical",
        "Humidity",
        "Length",
        "Light",
        "Mass",
        "Pressure",
        "Temperature",
        "Time"
    ]
  }
}
```

1. Name of the COM object to load for the [Microsoft Excel Application](https://learn.microsoft.com/en-us/office/vba/api/overview/excel). Default value is `Excel.Application`.

2.  The path to the `git` executable. Default value assumes that `git` is available on the `PATH` environment variable.

    Can use the `~` character to expand the user's home directory.

3.  The network interface to run the server on. Default value is `0.0.0.0` (use all network interfaces).

4.  Path to the [LibreOffice](https://www.libreoffice.org/) executable. Default value is `C:\Program Files\LibreOffice\program\soffice.com` (Windows) and `libreoffice` (Linux, macOS).

5.  Customise the Navigation Bar (at the top of each page).

6.  The colour of the Navigation Bar. Default value is `dark`.

    Main options are `primary`, `light` and `dark`. You can also choose one of the other contextual classes provided by Bootstrap (`secondary`, `success`, `warning`, `danger`, `info`, `white`) or any valid CSS colour of your choice (e.g., a hex code, a decimal code or a CSS colour name).

7.  Whether to apply the `navbar-dark` class to the Navigation Bar. Default value is `true`.

    Causes text in the children of the Navigation Bar to use light or dark colours for contrast and visibility.

8.  Customise the logo (image) to display in the Navigation Bar.

9.  Image height (in pixels). Default value is `50`.

10.  Amount of space (in pixels) required on the left side of the image. Default value is `5`.

11.  Amount of space (in pixels) required on the right side of the image. Default value is `25`.

12. Image source. Default value is an empty string (i.e., do not display an image).

    Can be a relative path to an image file in the `static` directory (e.g., `static/logo.png`) or a URL to an image file.

13. Name of the National Metrology Institute. Default value is `MSL`.

    This text is displayed in the title bar of the web browser and on the API web page.

14. The path to the `pdflatex` executable. Default value assumes that `pdflatex` is available on the `PATH` environment variable.

    Can use the `~` character to expand the user's home directory.

15. The network port to run the server on. Default value is `17025`.

16. Customise how pricing information is displayed. See [d3-formatLocale](https://d3js.org/d3-format#formatLocale) for more information.

17. The format to use to display the price value. Default value is `,.2f`. See [d3-format](https://d3js.org/d3-format) for more information.

18. The symbol to use for the decimal point. Default value is `.`.

19. The symbol to use for the group separator. Default value is `,`.

    Note that the thousands property name is a misnomer, as the grouping definition allows groups other than thousands (3).

20. The array of group sizes, cycled as needed. Default value is `[3]`.

21. The currency symbols to use for each price.

22. Price prefix symbol. Default value is an empty string.

23. Price suffix symbol. Default value is an empty string.

24. An array of directories to the equipment registers to make available in the web application. Default value is an empty array.

    Can use the `~` character to expand the user's home directory.

25. The number of seconds to wait after calling `dash.set_props` in a callback. Default value is `0.01`.

    If the value is too small, components might not update properly while the dash callback is running.

26. Customise the validation of `<sha256>` elements in an equipment register. Default is an empty JSON object, which sets `skip` to `false` and an empty `roots` array for every equipment register.

27. The name of the team that is responsible for the equipment register.

28. Whether to skip validating `<file>` and `<digitalReport>` elements containing a sha256 checksum. Default value is `false`.

29. Additional root paths to use during validation. Default value is an empty array.

    These paths may be required when validating `<file>` or `<digitalReport>` elements that specify a relative path for the value of the `<url>` element.

30. Path to the *static* directory. Default value is `static`, which is relative to where the `msl-equipment-validate` package is installed.

    You can save the favicon.ico, webapp.css and the logo image here.

31. The name of a [Bootstrap](https://bootswatch.com/) theme to use for the web application. Default value is `BOOTSTRAP`.

32. Path to the [veraPDF](https://verapdf.org/) executable. Default value assumes that `verapdf` is available on the `PATH` environment variable.

    Can use the `~` character to expand the user's home directory.

33. An array of allowed [veraPDF](https://verapdf.org/) validation profiles.

    The veraPDF tool is run with automatic profile detection (based on a PDF file's metadata). If veraPDF claims that a PDF passes validation but the detected profile name does not start with any of these allowed profile names then the PDF is flagged as being invalid.

    All PDF/A-3 *flavours* are supported by default. The full list of veraPDF-supported profiles can be viewed by running `verapdf --list`.

34. Name of the COM object to load for the [Microsoft Word Application](https://learn.microsoft.com/en-us/office/vba/api/overview/word). Default value is `Word.Application`.

35. Settings for adding XMP metadata to a PDF/A document.

36. The *Issued Date* format that is used in the `dc:subject` field (Dublin Core keywords). Default value is `%d/%m/%Y`.

37. An array of allowed *Document* values that can be used in the `dc:subject` field (Dublin Core keywords). The default values are shown.

38. An array of allowed *Section* values that can be used in the `dc:subject` field (Dublin Core keywords). The default values are shown.


## Release Notes {: #webapp-release-notes }

--8<-- "packages/webapp/CHANGELOG.md"