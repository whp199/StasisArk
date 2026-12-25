# The Bible on the stand

`bible.txt.gz` is the whole Douay-Rheims Bible, 73 books and 35,811 verses, in Bishop Challoner's revision as American printers had it in 1899. The text is in the public domain. `stasisark/scripture.py` reads it. `make_bible.py` made it; the ship never runs that, and it is under the licence of the project.

## Where it came from

`make_bible.py` wants a folder with these files, under these names:

| file | what it is | from |
|---|---|---|
| `engDRA_vpl.zip` | Douay-Rheims, American edition of 1899, digital text of eBible.org, public domain | https://ebible.org/Scriptures/engDRA_vpl.zip |
| `pg1581.txt` | Douay-Rheims, Challoner's revision, Project Gutenberg no. 1581, public domain in the USA | https://www.gutenberg.org/ebooks/1581 (plain text, UTF-8) |
| `holybibletransla00balt_djvu.txt`, `holybibletransl00balt_djvu.txt` | two scanned copies of John Murphy's edition, Baltimore, copyright 1914 | https://archive.org/download/holybibletransla00balt/holybibletransla00balt_djvu.txt and so on |
| `theholybibletran00unknuoft_djvu.txt` | P. J. Kenedy, New York: Murphy's edition, set again | the same way |
| `holybibletransla01unse_djvu.txt`, `holybibletransla00soui_djvu.txt` | B. Herder, St. Louis, and M. FitzGibbon, Sioux City: one edition made in Belgium, with approbations up to 1912 | the same way |
| `holybibletransla00denv_djvu.txt` | Benziger, New York, catalogued as 1899 | the same way |
| `eng-kjv_vpl.zip`, `eng-kjv_usfm.zip` | King James Version, only for the numbers of verses and the spelling of names | https://ebible.org/Scriptures/eng-kjv_vpl.zip and so on |
| `eng-web_vpl.zip`, `eng-web_usfm.zip` | World English Bible, for the same, public domain | https://ebible.org/Scriptures/eng-web_vpl.zip and so on |

## How it was made, and how good it is

Neither digital text is clean. eBible's has slips of the scanner, Gutenberg's lacks words and clauses. Of the 35,811 verses 23,355 were the same in both, 8,328 differed in punctuation only, 1,241 in capitals, 25 in the number, and 2,862 in words. The printed pages decided, by the six scans. Of 3,029 places where the words differed they settled 2,891 clearly; the rest was read by eye. Where the printers themselves differ, Murphy's edition counts most. Where both digital texts agree, nothing was changed unless the pages clearly spoke against them.

At the end every verse was laid on all six pages again, this time as a whole. 35,192 of them stand there word for word on one page or more, even the way a machine reads old print; and wherever most pages had something else, it was read by eye. That found five verses where a phrase that comes twice had led the first comparison astray. They are in `FIXES` in `make_bible.py`, with all the other corrections made by hand.

The result was then compared with a third text that had no part in it, the module DRC 2.0 of the CrossWire Bible Society (https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/DRC.zip, public domain). Of 35,802 verses in both, 33,966 are the same word for word. 1,482 differ in one word, mostly a name that is modernised there, 159 in two or three, 134 in how a word is joined ("any thing"), and 61 in more, where one side leaves something out or divides a verse elsewhere. (All of these numbers were counted before the second reading, which changed 21 verses.)

Then somebody read it who had no part in the making, and who took for granted that there were mistakes in it. Two sources served that had not been used before:

- The edition of 1899 itself. https://archive.org/details/holybible00balt is a photographic reprint (Tan Books, 1971) of John Murphy's edition, Baltimore 1899. 98.99 per cent of the words were found on its pages at once, and the rest was looked up there.
- One more digital copy, https://github.com/xxruyle/Bible-DouayRheims. It has 35,781 verses in common with this one, and no verse that is missing here. 30,935 are the same word for word; nearly all the others differ because it follows another printing.

That found six verses with a wrong word (Numbers 26:12, 1 Samuel 17:28, Job 12:16, 13:8 and 14:8, 1 Maccabees 11:49) and fifteen with a wrong mark. The last three lines of `FIXES` put them right.

One sentence is here although the page of 1899 skips it: "And he commanded the multitude to sit down upon the ground", in Mark 8:6. The Latin has it, and so have later printings of the same edition.

The old spelling is kept: shew, tunick, for ever, to day. So are printed capitals, as in "a CHILD IS BORN to us". Two verses are shorter than in other copies of Challoner's text, and all six pages and the page of 1899 have them so: Judges 7:18 (without "and shout together to the Lord and to Gedeon") and Hebrews 11:9 (without "of promise, as in a strange country").

Left out are the notes, the introductions to the books, the summaries of chapters, the references, the Hebrew letters over the parts of Psalm 118, and the two prologues that stand before the first verse of Sirach and of Lamentations. What stands before a first verse and has no number of its own, the titles of psalms and of Baruch 6, is in verse 1.

Seven last verses have a number here that no printed page gives them, for there they run on from the verse before: Genesis 5:32, 2 Samuel 13:39, Psalms 28:11 and 150:6, Amos 9:15, John 11:57 and 2 Corinthians 1:24, as this book counts. eBible's copy numbers them, and so do modern Bibles.

## Numbers

This book counts like the Latin Vulgate, and most people ask in the numbers of a modern Bible. No table was trusted for that. The King James and the World English Bible were laid beside this text word by word, and the numbers were read off; "modern" always means theirs, with the title of a psalm as verse 0. Some things had to be decided:

- Tobit, Judith and Sirach were translated from other old copies than the ones modern Bibles use, and tell some things in another order or not at all. There the modern number leads to the nearest thing. About 150 of those verses were settled by reading both; they are in `READ` in `make_bible.py`.
- Daniel 3:24-30 is the king's amazement in most Bibles and the prayer of Azariah in Catholic ones. It is read as most Bibles have it. From 3:31 on the song is found by the Catholic numbers, and "in this book" always asks for the numbers here.
- Esther 10:4 to 16:24 stands at the end, where Saint Jerome put it.
- Genesis 49:32 is not here at all. The Latin goes straight to what modern Bibles call 49:33, and whoever asks for it is told so.
- Sometimes a clause of their verse stands in the verse beside it here. "Christ died for us" ends their Romans 5:8 and begins our 5:9. Then both verses are given, and the name says so.

The second reading went over these numbers as well. Six Bibles that had no part in them were laid beside this one, by their words: the American Standard Version, the Revised Version with the deuterocanonical books, Young's, Darby's, Webster's and the Bible in Basic English, all from eBible.org. That found about twenty numbers that led to the wrong verse or missed the main part, 22 that gave a verse too many, and about 150 clauses that stand in the verse beside. They are in `SEEN` in `make_bible.py`, and those of Tobit and Sirach in `READ`.

Only then was a published table laid beside the result, TVTMS of STEPBible.org (CC BY 4.0). 31,220 numbers can be compared. 30,847 are the same. In 302 there is the verse of the table, and beside it another that has a clause of theirs. In 71 the table has another verse. All of these were read, and the words are on the side of this file.

## How to read the file

Unpacked it is plain ASCII, one thing a line:

1. a line that says what it is;
2. 73 lines, one for each book: `code|name in this book|verses in each chapter|differences`. `10-19` in the place of a number means that the verses of this chapter are called 10 to 19 (Psalm 115; 147 is alike);
3. one line `words|Noah=Noe honor=honour ...`: words of modern Bibles and what stands here instead, for looking things up;
4. an empty line, and after it all the verses in order, one a line.

A difference is `here=there`. `9:1-14=9:0-13`: verses 1 to 14 of chapter 9 are 0 to 13 in a modern Bible. `14:12=14:12+14:11`: this verse is their 14:12 and has a part of their 14:11 as well. `3:24-90=`: they do not have these. What is not listed has the same number there.
