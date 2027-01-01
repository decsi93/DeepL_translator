A GUI application that uses DeepL's API to translate documents, the main target is to be able to mass-translate documents even for less technical users hence the GUI, can be used to put watermarks on the documents, that support it (_.docx, .pptx, .xlsx, .pdf, .html_), however at this time only _.pdf_ files can be equipped with a watermark because I yet to implement the rest.
Currently, I am in the works of separating the GUI from the main translator part, so that it's more readable.
In the future, I want to make a web app using Django 

If you want to use the most up-to-date version it's usually gonna be the "work" branch, which is broken right now because I forgot to update the main branch to the latest stable version, so yeah...

## Setting the DeepL key

The program reads your DeepL API key from the environment variable `DEEPL_API_KEY`. On Windows, set it once in a Command Prompt, then open a new window and start the program from there:

    setx DEEPL_API_KEY "your key"

Never put the key in a file of this repo: it is public.

The program needs version 1.22 or newer of the `deepl` package:

    python -m pip install --upgrade deepl

# Errors
What goes wrong during a translation is shown in the window and added to `errors.log`, in the folder that the program runs in. Each line has the message and the local time. If DeepL already has the document, the line also has the id and the key that DeepL gave it: keep the file to yourself. The older `error_logs.txt` isn't used any more.

A new translation replaces an earlier one with the same name. If that isn't possible, for example because the earlier one is open in another program, the new one stays in `Done` under a name that begins with `partial-`. The error names both files. A program that is closed in the middle of a translation can leave an unfinished file with such a name: delete it.
