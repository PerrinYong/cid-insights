# SiYuan official README (bounded snapshot)

SiYuan is a privacy-first personal knowledge management system, supporting fine-grained block-level reference and Markdown WYSIWYG.

## Features

Most features are free, even for commercial use.

* Content block
  * Block-level reference and two-way links
  * Custom attributes
  * SQL query embed
  * Protocol `siyuan://`
* Editor
  * Block-style
  * Markdown WYSIWYG
  * List outline
  * Block zoom-in
* Export
  * Block ref and embed
  * Standard Markdown with assets
  * PDF, Word and HTML
* Database
  * Table view
* Flashcard spaced repetition
* AI writing and Q/A chat via OpenAI API
* Tesseract OCR
* Web clipping
* PDF Annotation link
* Android, iOS and HarmonyOS
* Docker deployment
* API
* Community marketplace

## Data storage

Data is saved in the workspace folder. The workspace data folder contains the data files, in which the `assets` folder is used to save all inserted assets, and the `.sy` suffix file is used to save the document data. The `.sy` suffix file is a JSON file.

It is not recommended to use third-party synchronization disks to directly synchronize data under the `data` folder, because it may cause data corruption.

## Docker Hosting

Docker deployment can only be accessed using browsers. It does not support desktop and mobile application connections, and only supports file import and export.

## License

SiYuan is completely open source, and contributions are welcome.
