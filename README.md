# componentry

A catalogue for electronic components that looks like a book, in the terminal.

![the resistors page](docs/screenshot.png)

Every kind of component has its own section, with a table on the right page and the selected component on the left. The drawings follow the data: resistors have their real color bands, LEDs their color, ceramic capacitors the code that's printed on them.

## Running it

You need Python 3.11 or newer. On macOS and Linux there are no dependencies:

```
git clone https://github.com/triggio0/componentry
cd componentry
python3 main.py
```

On Windows, `pip install windows-curses` first.

If you'd rather have a `componentry` command, run `pip install .` in the repo. Your data will then be in `~/componentry` instead of the repo folder.

The book adapts to the size of the terminal, but it's nicer in a big one.

## Using it

`a` and `d` turn the pages, the arrows move around, `enter` selects and `esc` goes back. The other keys are written at the bottom of the left page when you can use them.

To add a component, type what's printed on it and the fields it recognizes fill themselves in:

| section | you type | you get |
|---|---|---|
| BJTs | `bc547b` | NPN, 45 V, 100 mA, TO-92 |
| BJTs | `1AM` | it's the SMD marking of a MMBT3904 |
| capacitors | `104` | 100 nF, ceramic |
| resistors | `yellow violet red gold` | 4.7 kΩ, 5% |
| potentiometers | `B10K` | 10 kΩ, linear |

For resistors you can also go up to the drawing and change the bands there. Some values are guessed from the part number, so check the datasheet if it matters.

`s` searches in the current section:

```
4k7             this value
res:1k..10k     a range in one column (the start of its name is enough)
qty:<5          what's running out
npn to-92       both of them
```

## Your data

It's all in `catalogue.db`, an SQLite file that the app creates and git ignores. From the index page you can export and import it as `.csv` (to edit it in a spreadsheet) or `.db`. Before every import the old catalogue is saved in `backups/`.

## License

[MIT](LICENSE)
