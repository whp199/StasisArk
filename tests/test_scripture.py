"""The Bible on the stand: the right words under the right numbers, whatever somebody calls them, and never a word that is not in it."""

from __future__ import annotations

import re
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

import pytest

from stasisark import scripture
from stasisark.scripture import NotThere, Passage, books, look_up, search

BIBLE = scripture._open()
ENDS = """Genesis: In the beginning God created ... laid in a coffin in Egypt. | Exodus: These are the names of the ... throughout all their mansions. | Leviticus: And the Lord called Moses, ... of Israel in mount Sinai.
Numbers: And the Lord spoke to Moses ... Jordan over against Jericho. | Deuteronomy: These are the words, which ... Moses did before all Israel. | Joshua: Now it came to pass after ... given him in mount Ephraim.
Judges: After the death of Josue ... seemed right to himself. | Ruth: In the days of one of the ... begot Isai, Isai begot David. | 1 Samuel: There was a man of Ramathaimsophim, ... Jabes: and fasted seven days.
2 Samuel: Now it came to pass, after ... plague was stayed from Israel. | 1 Kings: Now king David was old, and ... that his father had done. | 2 Kings: And Moab rebelled against ... all the days of his life.
1 Chronicles: Adam, Seth, Enos, ... kingdoms of the countries. | 2 Chronicles: And Solomon the son of David ... with him, and let him go up. | Ezra: In the first year of Cyrus ... that had borne children.
Nehemiah: The words of Nehemias the ... my God, unto good. Amen. | Tobit: Tobias of the tribe and city ... all that dwelt in the land. | Judith: Now Arphaxad king of the ... that time until this day.
Esther: In the days of Assuerus, ... of contempt, and disobedience. | Job: There was a man in the land ... old man, and full of days. | Psalms: Blessed is the man who hath ... praise the Lord. Alleluia.
Proverbs: The parables of Solomon, ... praise her in the gates. | Ecclesiastes: The words of Ecclesiastes, ... whether it be good or evil. | Song of Songs: Let him kiss me with the ... mountains of aromatical spices.
Wisdom: Love justice, you that are ... times, and in every place. | Sirach: All wisdom is from the Lord ... your reward in his time. | Isaiah: The vision of Isaias the ... loathsome sight to all flesh.
Jeremiah: The words of Jeremias the ... all the days of his life. | Lamentations: Aleph. How doth the city ... exceedingly angry against us. | Baruch: And these are the words of ... shall be far from reproach.
Ezekiel: Now it came to pass in the ... that day, The Lord is there. | Daniel: In the third year of the ... Daniel out of the lions' den. | Hosea: The word of the Lord, that ... transgressors shall fall in them.
Joel: The word of the Lord that ... Lord will dwell in Sion. | Amos: The words of Amos, who was ... them, saith the Lord thy God. | Obadiah: The vision of Abdias. Thus ... kingdom shall be for the Lord.
Jonah: Now the word of the Lord ... their left, and many beasts? | Micah: The word of the Lord that ... fathers from the days of old. | Nahum: The burden of Ninive. The ... thy wickedness passed continually?
Habakkuk: The burden that Habacuc the ... high places singing psalms. | Zephaniah: The word of the Lord that ... your eyes, saith the Lord. | Haggai: In the second year of Darius ... saith the Lord of hosts.
Zechariah: In the eighth month, in the ... Lord of hosts in that day. | Malachi: The burden of the word of ... the earth with anathema. | 1 Maccabees: Now it came to pass, after ... priest after his father.
2 Maccabees: To the brethren the Jews ... But here it shall be ended. | Matthew: The book of the generation ... consummation of the world. | Mark: The beginning of the gospel ... with signs that followed.
Luke: Forasmuch as many have taken ... praising and blessing God. Amen. | John: In the beginning was the ... books that should be written. | Acts: The former treatise I made, ... all confidence, without prohibition.
Romans: Paul, a servant of Jesus ... for ever and ever. Amen. | 1 Corinthians: Paul, called to be an apostle ... all in Christ Jesus. Amen. | 2 Corinthians: Paul, an apostle of Jesus ... Ghost be with you all. Amen.
Galatians: Paul, an apostle, not of ... your spirit, brethren. Amen. | Ephesians: Paul, an apostle of Jesus ... Christ in incorruption. Amen. | Philippians: Paul and Timothy, the servants ... be with your spirit. Amen.
Colossians: Paul, an apostle of Jesus ... Grace be with you. Amen. | 1 Thessalonians: Paul and Sylvanus and Timothy: ... Christ be with you. Amen. | 2 Thessalonians: Paul, and Sylvanus, and Timothy, ... Christ be with you all. Amen.
1 Timothy: Paul, an apostle of Jesus ... Grace be with thee. Amen. | 2 Timothy: Paul, an apostle of Jesus ... Grace be with you. Amen. | Titus: Paul, a servant of God, and ... God be with you all. Amen.
Philemon: Paul, a prisoner of Christ ... be with your spirit. Amen. | Hebrews: God, who, at sundry times ... Grace be with you all. Amen. | James: James the servant of God, ... cover a multitude of sins.
1 Peter: Peter, an apostle of Jesus ... are in Christ Jesus. Amen. | 2 Peter: Simon Peter, servant and ... the day of eternity. Amen. | 1 John: That which was from the beginning, ... yourselves from idols. Amen.
2 John: The ancient to the lady Elect, ... sister Elect salute thee. | 3 John: The ancient to the dearly ... Salute the friends by name. | Jude: Jude, the servant of Jesus ... for all ages of ages. Amen.
Revelation: The Revelation of Jesus Christ, ... Christ be with you all. Amen."""      # compared with two other digital texts, in which only names like Josue are modernised here and there
KING_JAMES = "1533 1213 859 1288 959 658 618 85 810 695 816 719 942 822 280 406 167 1070 2461 915 222 117 1292 1364 154 1273 357 197 73 146 21 48 105 47 56 53 38 211 55 1071 678 1151 879 1007 433 437 257 149 155 104 95 89 47 113 83 46 25 303 108 105 61 105 13 14 25 404"      # how many verses each of its 66 books has


PSALMS = """1:1 the counsel of the ungodly | 2:7 this day have I begotten thee | 3:5 I have slept and have taken my rest | 4:8 In peace in the selfsame I will sleep | 6:4 deliver my soul | 7:11 God is a just judge | 8:4 What is man that thou art mindful of him? | 9:1 with my whole heart | 9:20 may know themselves to be but men
10:1 Why, O Lord, hast thou retired afar off? | 10:14 a helper to the orphan | 10:18 To judge for the fatherless | 11:3 what has the just man done? | 12:6 as silver tried by the fire | 13:1 wilt thou forget me unto the end? | 14:1 There is no God | 15:1 who shall dwell in thy tabernacle? | 16:10 nor wilt thou give thy holy one to see corruption
17:8 as the apple of thy eye | 18:2 my firmament, my refuge, and my deliverer | 19:1 The heavens shew forth the glory of God | 19:14 the meditation of my heart | 20:7 Some trust in chariots | 22:1 why hast thou forsaken me? | 22:16 They have dug my hands and feet | 22:18 upon my vesture they cast lots | 23:4 in the midst of the shadow of death
24:7 Lift up your gates | 25:4 teach me thy paths | 26:6 I will wash my hands | 27:1 my light and my salvation | 28:7 I have been helped | 30:5 in the morning gladness | 31:5 Into thy hands I commend my spirit | 32:1 whose sins are covered | 33:6 By the word of the Lord the heavens were established | 34:8 O taste, and see | 36:9 the fountain of life
37:4 the requests of thy heart | 38:1 Rebuke me not | 39:4 make me know my end | 40:8 That I should do thy will | 41:9 who ate my bread | 42:1 As the hart panteth | 43:4 to God who giveth joy to my youth | 44:22 as sheep for the slaughter | 45:6 is for ever and ever | 46:10 Be still and see that I am God | 48:1 in the city of our God | 49:12 senseless beasts
50:14 the sacrifice of praise | 51:10 Create a clean heart in me | 52:8 as a fruitful olive tree | 53:1 There is no God | 55:22 Cast thy care upon the Lord | 56:8 my tears in thy sight | 57:1 in the shadow of thy wings | 62:1 from him is my salvation | 63:1 my soul hath thirsted | 65:11 the crown of the year | 66:1 Shout with joy to God | 67:1 May God have mercy on us
68:5 the father of orphans | 69:9 the zeal of thy house | 69:21 they gave me vinegar to drink | 72:11 all nations shall serve him | 73:25 what have I in heaven? | 74:17 the summer and the spring | 78:2 I will open my mouth in parables | 80:1 Give ear, O thou that rulest Israel | 84:10 better is one day in thy courts | 85:10 justice and peace have kissed
86:5 plenteous in mercy | 88:13 in the morning my prayer | 89:1 The mercies of the Lord I will sing for ever | 90:10 threescore and ten years | 91:11 given his angels charge over thee | 92:12 like the palm tree | 95:8 harden not your hearts | 96:1 a new canticle | 98:4 make melody | 100:3 the sheep of his pasture | 102:25 thou foundedst the earth
103:12 As far as the east is from the west | 104:24 thou hast made all things in wisdom | 107:23 They that go down to the sea in ships | 110:1 Sit thou at my right hand | 110:4 Melchisedech | 111:10 the beginning of wisdom | 113:3 From the rising of the sun | 114:1 When Israel went out of Egypt | 114:8 fountains of waters | 115:1 to thy name give glory
115:4 silver and gold | 115:18 from this time now and for ever | 116:1 I have loved | 116:9 in the land of the living | 116:10 I have believed, therefore have I spoken | 116:15 the death of his saints | 116:19 in the midst of thee, O Jerusalem | 117:1 all ye nations | 118:22 The stone which the builders rejected | 118:24 This is the day
119:105 a lamp to my feet | 119:176 a sheep that is lost | 121:4 neither slumber nor sleep | 122:1 the house of the Lord | 126:5 sow in tears | 127:1 Unless the Lord build the house | 128:3 as olive plants | 130:1 Out of the depths | 130:3 who shall stand it | 133:1 to dwell together in unity | 136:1 his mercy endureth for ever | 137:1 Upon the rivers of Babylon
139:7 whither shall I flee | 139:14 wonderful are thy works | 141:2 as incense in thy sight | 143:2 no man living shall be justified | 144:4 like a shadow | 145:9 over all his works | 146:3 Put not your trust in princes | 147:1 because psalm is good | 147:4 the number of the stars | 147:11 them that hope in his mercy | 147:12 Praise the Lord, O Jerusalem
147:16 snow like wool | 147:20 to every nation | 148:3 O sun and moon | 149:1 in the church of the saints | 150:6 let every spirit praise the Lord"""      # the number in modern Bibles, and what this book says there. All were read beside the American Standard Version
ODD = """Exodus 7:25 after that the Lord struck the river | Exodus 8:1 Go in to Pharao | Exodus 8:5 bring forth frogs | Exodus 8:32 Pharao's heart was hardened | Numbers 16:35 destroyed the two hundred and fifty men | Numbers 16:50 after the destruction was over | Numbers 17:8 formed into almonds | Numbers 17:13 Are we all to a man to be utterly destroyed?
1 Kings 4:20 as the sand of the sea | 1 Kings 4:21 even to the border of Egypt | 1 Kings 4:34 to hear the wisdom of Solomon | 1 Kings 5:1 Hiram king of Tyre | 1 Kings 5:18 prepared timber and stones | 1 Chronicles 5:26 the river of Gozan | 1 Chronicles 6:1 Gerson, Caath, and Merari | 1 Chronicles 6:15 Now Josedec went out | 1 Chronicles 6:16 Gerson, Caath, and Merari
1 Chronicles 6:31 whom David set over the singing men | 1 Chronicles 6:81 Jazer with its suburbs | Nehemiah 4:1 he scoffed at the Jews | Nehemiah 4:6 So we built the wall | Nehemiah 4:7 the breaches began to be closed | Nehemiah 4:23 did not put off our clothes | Esther 10:3 how Mardochai of the race of the Jews | Esther 10:4 God hath done these things | Job 40:24 bore through his nostrils
Job 41:1 draw out the leviathan with a hook | Job 41:9 Behold his hope shall fail him | Job 41:10 I will not stir him up | Job 41:34 king over all the children of pride | Isaiah 8:22 a mist following them | Isaiah 9:1 the land of Zabulon | Isaiah 9:2 have seen a great light | Isaiah 9:21 Manasses Ephraim, and Ephraim Manasses | Daniel 3:23 fell down bound
Daniel 3:24 Did we not cast three men bound | Daniel 3:30 Then the king promoted Sidrach | Daniel 4:1 peace be multiplied unto you | Daniel 4:4 was at rest in my house | Daniel 4:37 them that walk in pride he is able to abase | Daniel 5:31 Darius the Mede | Daniel 6:1 a hundred and twenty governors | Daniel 13:1 his name was Joakim | Daniel 13:64 Daniel became great
Daniel 14:1 king Astyages was gathered to his fathers | Daniel 14:42 he cast into the den | Hosea 1:10 as the sand of the sea | Hosea 1:11 great is the day of Jezrahel | Hosea 2:1 You are my people | Hosea 2:23 Thou art my God | Hosea 11:12 compassed me about with denials | Hosea 12:1 Ephraim feedeth on the wind | Hosea 12:14 his blood shall come upon him
Hosea 13:16 Let Samaria perish | Hosea 14:1 Return, O Israel | Hosea 14:9 Who is wise, and he shall understand these things? | Joel 2:27 in the midst of Israel | Joel 2:28 your old men shall dream dreams | Joel 2:32 every one that shall call upon the name of the Lord | Joel 3:1 the captivity of Juda | Joel 3:10 Cut your ploughshares into swords | Joel 3:21 the Lord will dwell in Sion
Jonah 1:17 three days and three nights | Jonah 2:1 out of the belly of the fish | Jonah 2:10 it vomited out Jonas | Micah 4:13 I will make thy horn iron | Micah 5:1 they have laid siege against us | Micah 5:2 AND THOU, Bethlehem Ephrata | Micah 5:15 that have not given ear | Nahum 1:15 that preacheth peace | Nahum 2:1 watch the way | Nahum 2:13 burn thy chariots
Zechariah 1:18 four horns | Zechariah 1:21 These are the horns which have scattered Juda | Zechariah 2:1 a measuring line | Zechariah 2:13 Let all flesh be silent | Malachi 3:18 the difference between the just and the wicked | Malachi 4:1 kindled as a furnace | Malachi 4:6 the heart of the fathers | Acts 19:40 this day's uproar | Acts 19:41 he dismissed the assembly
2 Corinthians 13:12 with a holy kiss | 2 Corinthians 13:13 All the saints salute you | 2 Corinthians 13:14 the communication of the Holy Ghost | 3 John 14 mouth to mouth | 3 John 15 Peace be to thee | Revelation 12:17 the dragon was angry | Revelation 12:18 he stood upon the sand of the sea | Revelation 13:1 a beast coming up out of the sea | Revelation 13:18 six hundred sixty-six"""      # where Bibles are known to count differently
BESIDE = """Exodus 3:7 knowing their sorrow | Psalm 5:4 thou art not a God that willest iniquity | Psalm 5:5 Neither shall the wicked dwell near thee | Psalm 27:5 He hath exalted me upon a rock | Psalm 29:1 Bring to the Lord, O ye children of God | Psalm 59:4 without iniquity have I run | Psalm 69:19 In thy sight are all they that afflict me
Psalm 73:22 I knew not | Psalm 73:23 I am always with thee | Psalm 90:5 Things that are counted nothing | Psalm 124:4 Our soul hath passed through a torrent | Ecclesiastes 1:9 Nothing under the sun is new | Wisdom 7:22 the worker of all things, taught me | Ezekiel 40:8 the porch of the gate within, was one reed
Hosea 5:15 In their affliction they will rise early to me | Micah 5:12 I will take away sorceries out of thy hand | Tobit 7:11 those seven husbands | Tobit 12:2 one half of all things | Sirach 1:19 And it hath seen, and numbered her | Sirach 12:7 Give to the good
Sirach 17:3 after his own image | John 7:19 Why seek you to kill me? | Romans 5:8 Christ died for us | 2 Corinthians 6:17 I will receive you | Galatians 2:20 with Christ I am nailed to the cross | Philippians 2:8 in habit found as a man | Colossians 1:21 Yet now he hath reconciled | 1 Peter 3:15 with modesty and fear"""      # a clause of their verse, or the whole of it, that stands in the verse beside: these were once answered without it


def refuses(said):
    with pytest.raises(NotThere) as e: look_up(said)
    return str(e.value)


def lines(said, limit=10 ** 7): return look_up(said, limit).text.split("\n")


# ---- the book -----------------------------------------------------------------------------------------

def test_there_are_73_books_in_their_order():
    b = books(); assert len(b) == len(set(b)) == 73
    assert b[:5] == ["Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy"] and b[8:19] == ["1 Samuel", "2 Samuel", "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles", "Ezra", "Nehemiah", "Tobit", "Judith", "Esther"]
    assert b[20:27] == ["Psalms", "Proverbs", "Ecclesiastes", "Song of Songs", "Wisdom", "Sirach", "Isaiah"] and b[44:50] == ["1 Maccabees", "2 Maccabees", "Matthew", "Mark", "Luke", "John"] and b[-1] == "Revelation"


def test_the_first_and_the_last_verse_of_every_book():
    ends = dict(x.split(": ", 1) for x in re.split(r" \| |\n", ENDS)); assert list(ends) == books()
    for n, (book, (first, last)) in enumerate((b, x.split(" ... ")) for b, x in ends.items()):
        begin = lines(f"{book} 1")[0]; assert re.fullmatch(rf"(?:1:)?1 {re.escape(first)}.*", begin), (book, begin)      # "1:1" in Jonah: a verse of its first chapter is 2:1 here
        end = lines(book)[-1]; assert end.endswith(last), (book, end)
        i = BIBLE.books[n].chapters[0][0]; assert BIBLE.verse(i) == begin.partition(" ")[2]


def test_nobody_can_put_the_books_out_of_order():
    b = books(); b.sort(); assert books()[0] == "Genesis" and books() is not b


def test_the_text_is_clean():
    assert set(BIBLE.text) <= set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ .,:;?!()'-\n")      # so there are no numbers, marks of footnotes or tags in it
    verses = BIBLE.text.split("\n"); assert verses.pop() == "" and len(verses) == len(BIBLE.at) - 1 == 35811 and sum(len(b.chapters) for b in BIBLE.books) == 1334
    for v in verses:
        assert v == " ".join(v.split()) and (re.search("[a-z]{2}", v) or v == "A PRAYER OF HABACUC THE PROPHET FOR IGNORANCES.") and v.count("(") - v.count(")") in (-1, 0, 1), v
        assert not re.search(r" [,.;:?!)]|\( |[,;:]{2}|\.\.|[a-z][A-Z]|^[,.;:?!)-]", v), v
        assert not re.search(r"\b(?:Chapter|CHAPTER|Chap|Ver|DJVU|Digiti[sz]ed|Google|Vulgate|Douay|Rheims|Challoner)\b", v), v


def test_no_verse_stands_there_twice_in_a_row():
    verses = BIBLE.text.split("\n"); assert not [a for a, b in zip(verses, verses[1:]) if a == b]


@pytest.mark.parametrize("said, words", [
    ("Exodus 18:10", "out of the hand of Pharao, and out of the hand of the Egyptians, who hath delivered his people out of the hand of Egypt."), ("Exodus 27:10", "the heads of which with their engraving shall be of silver."), ("Judges 5:4", "and the heavens dropped water."),
    ("Psalm 119:149", "according to thy mercy: and quicken me according to thy judgment."), ("Isaiah 28:13", "Command, command again; command, command again: expect, expect again; expect, expect again: a little there"), ("Jeremiah 8:1", "and the bones of the priests, and the bones of the prophets, and the bones of the inhabitants of Jerusalem"),
    ("Baruch 6:1", "1 A copy of the epistle that Jeremias sent"), ("Mark 8:6", "And he commanded the multitude to sit down upon the ground. And taking the seven loaves"), ("Matthew 5:30", "rather than that thy whole body go into hell."), ("Hosea 11:1", "so hath the king of Israel passed away. Because Israel was a child, and I loved him"),
])
def test_it_says_what_the_printed_pages_say(said, words):
    """Places where one digital copy or both had lost words, or had them from the line beside: read off six scanned printings."""
    assert words in look_up(said).text


@pytest.mark.parametrize("said, words", [
    ("Numbers 26:12", "Jachin, of him is the family of the Jachinites:"), ("1 Samuel 17:28", "Why camest thou hither? and why didst thou leave"), ("Job 12:16", "he knoweth both the deceiver, and him that is deceived."), ("Job 13:8", "Do you accept his person,"), ("Job 14:8", "If its root be old in the earth,"),
    ("1 Maccabees 11:49", "they were discouraged in their mind, and cried"), ("Joshua 10:28", "destroyed it, with the edge of the sword"), ("Judith 15:7 in this book", "they were laden exceedingly."), ("Sirach 12:10", "Never trust thy enemy: for as a brass pot"), ("Sirach 14:23", "hearkeneth at her door:"), ("Lamentations 1:6", "that find no pastures: and"),
    ("Ezekiel 12:18", "eat thy bread in trouble: and drink"), ("Matthew 10:21", "and the father the son: and the children"), ("Matthew 15:29", "the sea of Galilee. And going up"), ("Matthew 17:20", "and it shall remove; and nothing"), ("Matthew 18:8", "or thy foot scandalize thee,"), ("Mark 8:20", "they say to him, Seven."),
    ("Luke 5:23", "Which is easier to say, Thy sins are forgiven thee; or to say, Arise and walk?"), ("1 Corinthians 10:26", "The earth is the Lord's, and the fulness"), ("Revelation 17:8", "The beast, which thou sawest,"), ("Revelation 19:6", "great thunders, saying, Alleluia: for"),
])
def test_it_says_what_the_page_of_1899_says(said, words):
    """Read off a photographic reprint of that edition, which nobody had looked at before."""
    assert words in look_up(said).text


# ---- the numbers ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("said, ref, first, last, more", [
    ("John 1:1-14", "John 1:1-14", "1 In the beginning was the Word, and the Word was with God, and the Word was God.", "full of grace and truth.", "John 1:15-51"),
    ("Luke 2:1-20", "Luke 2:1-20", "1 And it came to pass, that in those days there went out a decree from Caesar Augustus,", "as it was told unto them.", "Luke 2:21-52"),
    ("Luke 1:57-66", "Luke 1:57-66", "57 Now Elizabeth's full time of being delivered was come, and she brought forth a son.", "For the hand of the Lord was with him.", "Luke 1:67-80"),
    ("Genesis 8:6-12", "Genesis 8:6-12", "6 And after that forty days were passed, Noe, opening the window of the ark", "which returned not any more unto him.", "Genesis 8:13-22"),
    ("1 Cor 13", "1 Corinthians 13", "1 If I speak with the tongues of men, and of angels, and have not charity,", "but the greatest of these is charity.", None),
    ("Song of Songs 2:10-13", "Song of Songs 2:10-13 (Canticle of Canticles in this book)", "10 Behold my beloved speaketh to me: Arise, make haste, my love,", "Arise, my love, my beautiful one, and come:", "Song of Songs 2:14-17"),
    ("Revelation 21:1-5", "Revelation 21:1-5 (Apocalypse in this book)", "1 And I saw a new heaven and a new earth.", "for these words are most faithful and true.", "Revelation 21:6-27"),
    ("1 Samuel 3:1-10", "1 Samuel 3:1-10 (1 Kings in this book)", "1 Now the child Samuel ministered to the Lord before Heli,", "Speak, Lord, for thy servant heareth.", "1 Samuel 3:11-21"),
    ("Isaiah 9:2-7", "Isaiah 9:2-7", "2 The people that walked in darkness, have seen a great light:", "the zeal of the Lord of hosts will perform this.", "Isaiah 9:8-21"),
    ("Isaiah 9:6", "Isaiah 9:6", "6 For a CHILD IS BORN to us, and a son is given to us,", "the Father of the world to come, the Prince of Peace.", "Isaiah 9:7-21"),
    ("Joel 2:28", "Joel 2:28", "28 And it shall come to pass after this, that I will pour out my spirit upon all flesh:", "your young men shall see visions.", "Joel 2:29-32"),
    ("Malachi 4:2", "Malachi 4:2", "2 But unto you that fear my name, the Sun of justice shall arise,", "like calves of the herd.", "Malachi 4:3-6"),
    ("Zechariah 9:9", "Zechariah 9:9", "9 Rejoice greatly, O daughter of Sion, shout for joy,", "upon a colt the foal of an ass.", "Zechariah 9:10-17"),
    ("Jonah 1:17", "Jonah 1:17 (2:1 in this book)", "1 Now the Lord prepared a great fish to swallow up Jonas:", "three days and three nights.", None),
    ("1 Samuel 23:29", "1 Samuel 23:29 (1 Kings 24:1 in this book)", "1 Then David went up from thence,", "Engaddi.", None),
    ("Matthew 5:5", "Matthew 5:5 (5:4 in this book)", "4 Blessed are the meek: for they shall possess the land.", "possess the land.", "Matthew 5:4, 6-48"),
    ("John 6:68", "John 6:68 (6:69 in this book)", "69 And Simon Peter answered him: Lord, to whom shall we go?", "thou hast the words of eternal life.", "John 6:69-71"),
    ("Nehemiah 8:10", "Nehemiah 8:10 (2 Esdras in this book)", "10 And he said to them: Go, eat fat meats, and drink sweet wine,", "for the joy of the Lord is our strength.", "Nehemiah 8:11-18"),
    ("Tobit 12:6-8", "Tobit 12:6-8", "6 Then he said to them secretly: Bless ye the God of heaven,", "more than to lay up treasures of gold.", "Tobit 12:9-22"),
    ("Wisdom 3:1", "Wisdom 3:1", "1 But the souls of the just are in the hand of God,", "shall not touch them.", "Wisdom 3:2-19"),
    ("Sirach 6:14", "Sirach 6:14 (Ecclesiasticus in this book)", "14 A faithful friend is a strong defence:", "hath found a treasure.", "Sirach 6:15-37"),
])
def test_passages_in_the_names_and_numbers_of_today(said, ref, first, last, more):
    p = look_up(said, 4000); assert (p.ref, p.more) == (ref, more) and p.text.startswith(first) and p.text.endswith(last), p


@pytest.mark.parametrize("said, ref, text", [
    ("Psalm 23", "Psalm 23 (22 in this book)", "1 A psalm for David. The Lord ruleth me: and I shall want nothing."), ("Ps 23:4", "Psalm 23:4 (22:4 in this book)", "4 For though I should walk in the midst of the shadow of death, I will fear no evils, for thou art with me."),
    ("Psalm 51", "Psalm 51 (50 in this book)", "1 Unto the end, a psalm of David,"), ("Psalm 51:1", "Psalm 51:1 (50:3 in this book)", "3 Have mercy on me, O God, according to thy great mercy."), ("Psalm 51:10", "Psalm 51:10 (50:12 in this book)", "12 Create a clean heart in me, O God:"),
    ("Psalm 130", "Psalm 130 (129 in this book)", "1 A gradual canticle. Out of the depths I have cried to thee, O Lord:"), ("Psalm 46:10", "Psalm 46:10 (45:11 in this book)", "11 Be still and see that I am God;"), ("Psalm 19:1", "Psalm 19:1 (18:2 in this book)", "2 The heavens shew forth the glory of God,"),
    ("Psalm 42:1", "Psalm 42:1 (41:2 in this book)", "2 As the hart panteth after the fountains of water;"), ("Psalm 8:4", "Psalm 8:4 (8:5 in this book)", "5 What is man that thou art mindful of him?"), ("Psalm 121:1", "Psalm 121:1 (120:1 in this book)", "1 A gradual canticle. I have lifted up my eyes to the mountains,"),
    ("Psalm 10", "Psalm 10 (9:22-39 in this book)", "22 Why, O Lord, hast thou retired afar off?"), ("Psalm 114", "Psalm 114 (113:1-8 in this book)", "1 Alleluia. When Israel went out of Egypt,"), ("Psalm 115", "Psalm 115 (113:9-26 in this book)", "9 Not to us, O Lord, not to us; but to thy name give glory."),
    ("Psalm 116", "Psalm 116 (114-115 in this book)", "114:1 Alleluia. I have loved, because the Lord will hear the voice of my prayer."), ("Psalm 116:15", "Psalm 116:15 (115:15 in this book)", "15 Precious in the sight of the Lord is the death of his saints."),
    ("Psalm 147", "Psalm 147 (146-147 in this book)", "146:1 Alleluia. Praise ye the Lord, because psalm is good:"), ("Psalm 147:12", "Psalm 147:12", "12 Alleluia. Praise the Lord, O Jerusalem: praise thy God, O Sion."), ("Psalm 150", "Psalm 150", "1 Alleluia. Praise ye the Lord in his holy places:"),
])
def test_psalms_have_two_numbers(said, ref, text):
    p = look_up(said, 9999); assert p.ref == ref and p.text.startswith(text), p


def test_every_psalm_is_where_the_vulgate_has_it():
    where = lambda n: str(n) if n < 9 or n > 147 else {9: "9:1-21", 10: "9:22-39", 114: "113:1-8", 115: "113:9-26", 116: "114-115", 147: "146-147"}.get(n, str(n - 1))
    for n in range(1, 151):
        p = look_up(f"Psalm {n}", 99999); assert p.ref == (f"Psalm {n}" if where(n) == str(n) else f"Psalm {n} ({where(n)} in this book)") and p.more is None
        assert look_up(f"Psalm {where(n)} in this book", 99999) == p


@pytest.mark.parametrize("verses, book", [(PSALMS, "Psalm "), (ODD, ""), (BESIDE, "")], ids=["psalms", "odd places", "beside"])
def test_whoever_asks_for_a_verse_gets_the_one_that_says_it(verses, book):
    """By its words, for that is what somebody has in mind. A number proves nothing."""
    for said, words in (re.match(r"((?:[1-4] )?(?:[A-Z][a-z]+ )?\d+(?::\d+)?) (.+)", x).groups() for x in re.split(r" \| |\n", verses)):
        p = look_up(book + said, 9999); assert words in p.text and p.text.count("\n") < 3 and look_up(p.ref, 9999) == p, (said, p)


@pytest.mark.parametrize("said", "Genesis 31:20 | Genesis 36:38 | Exodus 25:25 | Exodus 26:34 | Leviticus 11:16 | Leviticus 13:36 | Numbers 15:5 | Numbers 31:18 | Numbers 34:6 | Numbers 35:19 | Judges 5:22 | 1 Samuel 15:13 | 1 Chronicles 8:32 | Job 9:28 | Job 11:18 | Job 22:2 | Job 30:6 | Psalm 74:9 | Psalm 85:3 | Psalm 119:23 | Isaiah 3:23 | Ezekiel 41:23 | Ezekiel 40:9 | Psalm 5:6 | Psalm 73:24 | Sirach 17:2".split(" | "))
def test_no_verse_comes_along_that_has_nothing_of_it(said):
    """Each of these once brought its neighbour too, because of a word that both have."""
    p = look_up(said); assert p.ref.split(" (")[0] == said and "\n" not in p.text


def test_a_verse_that_the_latin_never_had():
    assert look_up("Genesis 49:33").text.startswith("32 And when he had ended the commandments") and look_up("Genesis 49:31-33").ref == "Genesis 49:31-33 (49:31-32 in this book)"
    assert "the field" not in look_up("Genesis 49:31-33").text and look_up("Genesis 49:30-32").more == "Genesis 49:33"      # the field that was bought of the sons of Heth is their 49:32


def test_the_books_have_as_many_verses_as_in_the_king_james():
    """Nobody's table went into the numbers, so this proves something: they were read off the texts, and come out the same."""
    more = {"Esther": 10, "3 John": 1, "Revelation": 1}; count = iter(map(int, KING_JAMES.split()))      # what stands only in the Greek Esther, 10:4-13; and 3 John 15 and Revelation 12:18 as newer Bibles count them
    for n, book in enumerate(books()):
        if book in ("Tobit", "Judith", "Wisdom", "Sirach", "Baruch", "1 Maccabees", "2 Maccabees"): continue
        assert sum(v for c, v in scripture._numbers(n).last.items() if c <= {"Esther": 10, "Daniel": 12}.get(book, 150)) == next(count) + more.get(book, 0), book


def test_every_modern_number_leads_somewhere():
    for n, book in enumerate(books()):
        num = scripture._numbers(n); start = BIBLE.books[n].chapters[0][0]
        assert [(c, v) for c, last in num.last.items() for v in range(1, last + 1) if (c, v) not in num.held] == ([(49, 32)] if book == "Genesis" else []), book      # the Latin does not have that one
        assert sorted(num.span) == list(range(1, max(num.span) + 1)) and {start + i for c, z in num.span.values() for i in range(c - start, z - start + 1)} == set(range(start, start + len(num.by))), book


def test_the_name_of_a_verse_leads_back_to_it():
    for i in range(0, 35811, 41):                                             # all of them take ten seconds, and are right too
        n = BIBLE.book_of(i); ref = scripture._ref(n, [i]); p = look_up(ref, 99999); assert p.ref == ref and p.text == f"{BIBLE.number(n, i)[1]} {BIBLE.verse(i)}", ref


@pytest.mark.parametrize("said, same", [
    ("Joel 3:5", "Joel 2:32"), ("Joel 4:10", "Joel 3:10"), ("Malachi 3:19", "Malachi 4:1"), ("Malachi 3:20", "Malachi 4:2"), ("Zechariah 2:14", "Zechariah 2:10"), ("Isaiah 8:23", "Isaiah 9:1"), ("Genesis 32:33", "Genesis 32:32"), ("Hosea 2:25", "Hosea 2:23"), ("Micah 4:14", "Micah 5:1"), ("Nehemiah 3:38", "Nehemiah 4:6"),
])
def test_hebrew_ends_of_chapters(said, same):
    if said == "Joel 3:5": assert look_up(said).ref == "Joel 3:5"; return      # a verse that is there in everybody's count is not taken for another
    assert look_up(said) == look_up(same)


def test_daniel_and_what_only_catholic_bibles_have():
    assert look_up("Daniel 3:24-25").text.startswith("91 Then Nabuchodonosor the king was astonished") and look_up("Daniel 3:24-25").ref == "Daniel 3:24-25 (3:91-92 in this book)"
    assert look_up("Daniel 3:25 in this book").text.startswith("25 Then Azarias standing up prayed in this manner, and opening his mouth")
    song = lines("Daniel 3:57-73"); assert len(song) == 17 and song[0] == "57 All ye works of the Lord, bless the Lord: praise and exalt him above all for ever." and song[6].startswith("63 O ye stars of heaven, bless the Lord")
    whole = lines("Daniel 3"); assert len(whole) == 100 - 3 and whole[22].startswith("23 But these three men") and whole[50].startswith("51 Then these three as with one mouth") and whole[-1].startswith("97 ")
    assert look_up("Song of the Three Young Men").text.startswith("51 Then these three as with one mouth praised, and glorified, and blessed God in the furnace")
    assert look_up("Susanna 1-2").text == look_up("Daniel 13:1-2").text and "Joakim" in look_up("Susanna 1").text and look_up("Bel and the Dragon", 9999).text == look_up("Daniel 14", 9999).text
    assert look_up("Esther 14:1").text.startswith("1 Queen Esther also, fearing the danger")
    assert look_up("Letter of Jeremiah 1:1").text.startswith("1 A copy of the epistle that Jeremias sent to them that were to be led away captives into Babylon,") and look_up("Letter of Jeremiah").text == look_up("Baruch 6").text


# ---- how people ask --------------------------------------------------------------------------------------

@pytest.mark.parametrize("ref, ways", [
    ("Luke 2:1-20", "lk 2:1-20 | LUKE 2:1–20 | St. Luke 2, 1-20 | Lk 2,1-20 | luke ch. 2 v. 1 to 20 | Luke chapter 2, verse 1 through verse 20 | Luke ii. 1-20 | Lk2:1-20 | (Luke 2:1-20) | Luke 2:1-20 (KJV) | read Luke 2:1-20 please | The birth of Jesus, Luke 2:1-20 | verses 1 to 20 of Luke 2 | 2:1-20 Luke | Luke 2.1-20 | \"Glory to God\" (Luke 2:1-20) | luke chapter two, verses one to twenty"),
    ("Luke 2", "Luke chapter 2 | the Gospel according to St. Luke, chapter 2 | the second chapter of Luke | chapter 2 of Luke | Luke II | Luke two"),
    ("Psalm 23 (22 in this book)", "psalms 23 | Ps. 23 | Ps23 | the 23rd psalm | the twenty-third psalm | Psalm XXIII | Psalm 22 (23) | Psalm 23 (22) | Psalm 22 Vulgate | Douay Psalm 22 | Psalm 22 (Vulgate) | Vulg. Ps. 22 | the shepherd psalm | psalm twenty-three | Psalm 23 (22 in this book) | Psalm 23 KJV"),
    ("1 Corinthians 13", "1 Cor 13 | I Cor. 13 | 1Cor13 | first Corinthians 13 | First Letter of St. Paul to the Corinthians 13 | 1st Corinthians 13 | 1 Cornthians 13 | I Corinthians xiii | first Corinthians thirteen"),
    ("2 Kings 5:1-3 (4 Kings in this book)", "II Kings 5:1-3 | 2 Kgs 5:1-3 | second Kings 5:1-3 | 4 Kings 5:1-3 | 2 Kings 5:1-3 (4 Kings in this book)"),
    ("Matthew 5:3-12", "Matt. v. 3-12 | Mt 5,3-12 | the Beatitudes | Matthew chapter v, verses 3-12"), ("Jude 1:3", "Jude 3 | Jude v. 3 | Jude 1:3 | St Jude, verse 3"), ("John 3:16", "jn 3:16 | Jn3:16 | John iii. 16 | \"For God so loved the world\" (John 3:16) | John three sixteen | John three verse sixteen"),
    ("Song of Songs 2:10 (Canticle of Canticles in this book)", "Song of Solomon 2:10 | Canticle of Canticles 2:10 | Cant. 2, 10 | SoS 2:10 | Canticles 2:10"), ("Sirach 6:14 (Ecclesiasticus in this book)", "Ecclus. 6:14 | Ecclesiasticus 6:14 | Ben Sira 6:14 | Sir 6,14"),
    ("Exodus 20:1-17", "the Ten Commandments | 10 commandments"), ("Luke 15:11-32", "the parable of the prodigal son | prodigal son"), ("Luke 1:46-55", "Magnificat | the Canticle of Mary"), ("Psalm 51 (50 in this book)", "Miserere"), ("Psalm 130 (129 in this book)", "De profundis"),
])
def test_generous_reading(ref, ways):
    for way in ways.split(" | "): assert look_up(way, 9999).ref == ref, way


@pytest.mark.parametrize("ref, ways", [
    ("Luke 2", "read Luke 2 aloud | Luke 2 please | Luke 2 tonight | Luke 2 for Christmas | Luke 2 in English | Luke 2 again | I want to read Luke 2 | Could you read Luke 2 for me? | Can I hear Luke 2? | What does Luke 2 say? | Is Luke 2 about Christmas? | I am reading Luke 2 | Please open the Bible to Luke 2 and read it aloud | Here beginneth the second chapter of Luke | Luke (chapter 2) | Luke (2) | Luke #2 | the numbers in Luke 2"),
    ("Luke 2:7", "Luke (2:7) | Luke 2:7) | Luke (((((2:7 | Luke/2/7 | luke2v7 | Luke two:seven | Luke 2::7 | Luke 2:7% | <b>Luke 2:7</b> | cf. Lk 2:7 | see Lk 2:7 | Lc 2:7 | Luke chapter: 2 verse: 7 | {\"book\": \"Luke\", \"chapter\": 2, \"verse\": 7} | book=Luke&chapter=2&verse=7 | verse 7 of the second chapter of Luke | the second chapter of luke verse 7 | Luke 2:7 \U0001f600 | Luke 2:7\u200b | Luke 2\u22367"),
    ("Luke 2:1-7", "Luke 2:1~7 | Luke 2:1--7 | Luke 2:1..7 | Luke 2:1...7 | Luke 2:1-7\u2026"), ("Luke 2:7-8", "Luke 2:7 or 8"), ("Luke 2:7, 9", "Luke 2:7 and verse 9"), ("Luke 2-3", "Luke 2f | Luke chapters 2, 3 | Luke 2 - Luke 3"), ("Luke 20-21", "Luke 20-1"),
    ("Luke 2:1-20", "Luke 2:1-7; 8-20 | Luke 2:1 - Luke 2:20 | Book: Luke, Chapter: 2, Verses: 1-20 | {\"passage\": \"Luke 2:1-20\"} | Day 3: Luke 2:1-20 | 1. Luke 2:1-20 | Lc 2, 1-20 | Luke 2:1-20abc"),
    ("Luke 2:7-52", "Luke 2:7 ff. | Luke 2:7 onwards | Luke 2:7 following | Luke 2:7 and the following verses | Luke 2 from verse 7 | Luke 2 starting at verse 7 | Luke 2, beginning with verse 7"),
    ("Psalm 1", "Psalm 1 please | Psalm 1 the two ways | Psalm I the two ways"), ("Psalm 8", "I love Psalm 8"), ("Psalm 23 (22 in this book)", "Psalm (23) | Psalm 23/22 | Psalm 22/23 | Psalm #23 | {\"book\": \"Psalms\", \"chapter\": 23}"), ("Psalm 91 (90 in this book)", "Psalm 90/91 | the ninety-first psalm"),
    ("Psalm 119 (118 in this book)", "the hundred and nineteenth psalm | Psalm a hundred and nineteen | Psalm one nineteen | Psalm one hundred nineteen"), ("Psalm 121 (120 in this book)", "Psalm one twenty-one | the hundred and twenty-first psalm"),
    ("Psalm 98:1-6 (97:1-6 in this book)", "Ps 98:1, 2-3ab, 3cd-4, 5-6"), ("Nehemiah 8:2-6, 8-10 (2 Esdras in this book)", "Neh 8,2-4a.5-6.8-10"),      # as in a missal
    ("Genesis 1:1-2:3", "Gen 1,1-2,3 | Gen 1.1-2.3 | the creation story"), ("Genesis 1:1-3", "Gen.1.1-Gen.1.3"), ("Genesis 1:3", "the third verse of the first chapter of Genesis"), ("Isaiah 52:13-53:12", "Is 52,13-53,12"), ("Isaiah 7:14", "Isa\u00edas 7:14 | see Is 7:14"), ("Isaiah 9:1-6", "Reading I: Is 9:1-6 | Reading 1: Is 9:1-6"),
    ("1 Corinthians 13", "the thirteenth chapter of First Corinthians | A reading from the first letter of Saint Paul to the Corinthians 13:1-13 | 1.Kor 13"), ("1 Corinthians 13:4-7", "1 Cor 13:4 - 1 Cor 13:7 | 1Cor.13.4-1Cor.13.7"), ("2 Corinthians 5", "IICor 5"), ("Hebrews 1:1-6", "Second reading from Hebrews 1:1-6"),
    ("1 John 4", "John's first letter, chapter 4 | the first letter of John, chapter four"), ("John 3", "John, third chapter"), ("John 3:16", "John 3\u00b9\u2076 | Jn3v16 | chapter three of John verse sixteen | the third chapter of John, sixteenth verse"), ("Mark 4", "Mark 4 the storm"), ("2 Kings 2 (4 Kings in this book)", "2 Kings 2 aloud"),
    ("Matthew 5:3", "S. Matt. v. 3"), ("Matthew 5-7", "Matthew chapters 5, 6 and 7 | Matthew 5-Matthew 7 | Matthew 5:1 to Matthew 7:29"), ("Jude 1:3, 5", "Jude 3, 5"), ("Philemon 1:9-10, 12-17", "Phlm 9-10, 12-17"), ("Daniel 13:5, 7", "Susanna 5, 7"), ("Daniel 13 (13:1-64 in this book)", "Susanna and the elders | the story of Susanna"),
    ("Esther 14:1, 3-5, 12-14", "Esther C:12, 14-16, 23-25"), ("Esther 11:2-12:6", "Esther A:1-17"), ("Esther 15:1-16 (15:4-19 in this book)", "Esther D 1-16"), ("Esther 10:10", "Esther F 7"),      # the American Catholic Bible has letters for these
    ("Revelation 4 (Apocalypse in this book)", "Luke (Revelation 4)"),
])
def test_ways_of_asking_that_led_astray_once(ref, ways):
    """More than forty of them opened another chapter or another book, and said nothing. Most of the others were refused."""
    for way in ways.split(" | "): assert look_up(way, 10 ** 6).ref == ref, way


@pytest.mark.parametrize("names", [
    "GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH TOB JDT EST JOB PSA PRO ECC SNG WIS SIR ISA JER LAM BAR EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL 1MA 2MA MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV",      # as computers call them
    "Gn Ex Lv Nm Dt Jos Jgs Ru 1_Sm 2_Sm 1_Kgs 2_Kgs 1_Chr 2_Chr Ezr Neh Tb Jdt Est Jb Ps Prv Eccl Sg Wis Sir Is Jer Lam Bar Ez Dn Hos Jl Am Ob Jon Mi Na Hb Zep Hg Zec Mal 1_Mc 2_Mc Mt Mk Lk Jn Acts Rom 1_Cor 2_Cor Gal Eph Phil Col 1_Thes 2_Thes 1_Tm 2_Tm Ti Phlm Heb Jas 1_Pt 2_Pt 1_Jn 2_Jn 3_Jn Jude Rv",      # as American Catholics do
    "Gen. Exod. Lev. Num. Deut. Josh. Judg. Ruth 1_Sam. 2_Sam. 1_Kings 2_Kings 1_Chron. 2_Chron. Ezra Neh. Tob. Jth. Esther Job Ps. Prov. Eccles. Song_of_Sol. Wisd._of_Sol. Ecclus. Isa. Jer. Lam. Bar. Ezek. Dan. Hosea Joel Amos Obad. Jon. Mic. Nah. Hab. Zeph. Hag. Zech. Mal. 1_Macc. 2_Macc. Matt. Mark Luke John Acts Rom. 1_Cor. 2_Cor. Gal. Eph. Phil. Col. 1_Thess. 2_Thess. 1_Tim. 2_Tim. Titus Philem. Heb. James 1_Pet. 2_Pet. 1_John 2_John 3_John Jude Rev.",
], ids=["codes", "missal", "long"])
def test_the_usual_abbreviations(names):
    for short, book in zip(names.replace("_", "\t").split(" "), books(), strict=True): assert look_up(short.replace("\t", " ") + " 1").ref.partition(" 1")[0] == ("Psalm" if book == "Psalms" else book), short


def test_a_slip_of_the_pen_is_forgiven():
    for wrong, book in (x.split("=") for x in "Galations=Galatians Mrak=Mark Luek=Luke Jhon=John Ruht=Ruth Philipians=Philippians Pslams=Psalm Eccelsiastes=Ecclesiastes Revalation=Revelation Habbakuk=Habakkuk Deuteronmy=Deuteronomy".split()): assert look_up(f"{wrong} 1:3").ref.startswith(f"{book} 1:3"), wrong


def test_the_old_names_are_understood_too():
    for n, b in enumerate(BIBLE.books):
        if b.old in books() and b.old != b.name: continue                     # "1 Kings" is what people call 3 Kings today; see below
        assert look_up(f"{b.old} 1:1").text == look_up(f"{b.name} 1:1").text, b.old
    assert "Heli" in look_up("1 Kings 1:3 in the Douay").text and look_up("1 Kings 3 (Douay)").ref.startswith("1 Samuel 3:") and look_up("1 Kings 3:9").ref == "1 Kings 3:9 (3 Kings in this book)"


def test_several_at_once_and_parts():
    p = look_up("Isaiah 9:2-7; Luke 2:1-14"); assert p.ref == "Isaiah 9:2-7" and p.more == "Luke 2:1-14"
    assert look_up("Luke 2:1-3, 6-7").ref == "Luke 2:1-3, 6-7" and [x.split()[0] for x in lines("Luke 2:1-3, 6-7")] == ["1", "2", "3", "6", "7"]
    assert look_up("Genesis 1:31-2:2").text.split("\n")[1].startswith("2:1 So the heavens") and look_up("John 3:16ff").ref == "John 3:16-36" and look_up("John 3:16f").ref == "John 3:16-17" and look_up("John 3:35-end").ref == "John 3:35-36" and look_up("Psalm 119:105-12").ref.startswith("Psalm 119:105-112")
    for said, ref, more in (("Luke 2:1-14 and John 3", "Luke 2:1-14", "John 3"), ("Read Genesis 1:1-3 and John 1", "Genesis 1:1-3", "John 1"), ("1 John 4 and John 3", "1 John 4", "John 3"), ("Matthew 3 and Luke 2", "Matthew 3", "Luke 2"), ("Luke 2:7 Luke 2:7 Luke 2:7", "Luke 2:7", "Luke 2:8-52"),
                            ("Mt 5:1-12a or Lk 6:20-23", "Matthew 5:1-12", "Luke 6:20-23"), ("Is 62:1-5 / Ps 89 / Acts 13:16-17, 22-25 / Mt 1:1-25", "Isaiah 62:1-5", "Psalm 89; Acts 13:16-17, 22-25; Matthew 1"), ("the Hail Mary", "Luke 1:28, 42", "Luke 1:43-80")):
        assert (look_up(said).ref, look_up(said).more) == (ref, more), said


@pytest.mark.parametrize("said, sentence", [
    ("Genesis 51", "Genesis has 50 chapters, so there is no chapter 51."), ("Luke 2:60", "Luke 2 has 52 verses, so there is no verse 60."), ("Psalm 151", "There are 150 psalms, so there is no Psalm 151."), ("Jude 2:1", "Jude has only one chapter."), ("Genesis 1:0", "Genesis 1 has no title of its own."),
    ("Corinthians 13", "There is more than one. Is it 1 Corinthians or 2 Corinthians?"), ("Hezekiah 3:5", "There is no book called \"Hezekiah\" in this Bible. Ask for something like Luke 2:1-20 or Psalm 23."), ("Enoch 1", "There is no book called \"Enoch\" in this Bible. Ask for something like Luke 2:1-20 or Psalm 23."),
    ("love your enemies", "There is no book called \"love your enemies\" in this Bible. Ask for something like Luke 2:1-20 or Psalm 23, or search for the words."), ("who am I", "There is no book called \"who am I\" in this Bible. Ask for something like Luke 2:1-20 or Psalm 23, or search for the words."),
    ("3:16", "Which book is that in? Ask for something like Luke 2:1-20 or Psalm 23."), ("", "Which passage? Ask for something like Luke 2:1-20 or Psalm 23."), ("Luke 0", None), ("Luke 2:1:3", None), ("Luke 2:1-20xyz", None), ("Gen 1:26-2", None), ("Luke 2:1-20 21-40", None),
    ("Genesis 49:32", "Genesis 49:32 is not in this book. The Latin that it was made from does not have that verse."), ("2 John 14", "2 John has 13 verses, so there is no verse 14."), ("the Bible", "Which passage? Ask for something like Luke 2:1-20 or Psalm 23."),
    ("Luke verse 7", "Which chapter of Luke? Ask for something like Luke 2:1-20 or Psalm 23."), ("Psalm verse 3", "Which psalm? Ask for something like Luke 2:1-20 or Psalm 23."), ("Esther C 31", "Part C of Esther has 30 verses, so there is no verse 31."),
    ("John 3:16:17", "\"John 3:16:17\" is hard to make out. Ask for something like Luke 2:1-20 or Psalm 23."), ("Luke 2:1 and Enoch 3", "There is no book called \"Enoch\" in this Bible. Ask for something like Luke 2:1-20 or Psalm 23."),
])
def test_what_is_not_there_is_said_in_a_sentence(said, sentence):
    e = refuses(said); assert re.fullmatch(r"[A-Z1-4\"].*[.?]", e) and (sentence is None or e == sentence)
    with pytest.raises(ValueError): look_up(said)


def test_nothing_anybody_types_breaks_it():
    for said in ("?", "((", "))", "Luke 2:", "Luke :", "Luke -", "Luke 2:-", "Luke 2:5-3", "1", "1 2 3", "Luke 99999999999999999999", "Luke 2:1-99999999999999", "\0", "\n\n", "Psalm", "1 1 1 " * 99, "x" * 9999, "Luke 2:1," * 200, "漢字 3:16", "Lükas 2", "Luke 2:1;;;3", "[]", "\\", "a:b", "v", "ch. v.", "Psalm title", "Mark one", ".", "Ps ( )", "&", "Luke & John", "a " * 200, "( " * 200, "i am " * 80, "1-" * 200, "luke 2:1 to " * 33, "psalm one " * 40, "Luke 2:1-" + "9" * 380, "Esther A", "Esther G 3", "Luke 2-3-4", "1 2 John"):
        t = time.perf_counter()
        try: assert isinstance(look_up(said), Passage)
        except NotThere as e: assert len(str(e)) < 200
        assert time.perf_counter() - t < 1
        assert isinstance(search(said), list)


# ---- how much of it ------------------------------------------------------------------------------------------

def test_a_long_passage_is_cut_between_verses_and_goes_on():
    p = look_up("Luke 2"); assert len(p.text) <= 2600 and p.ref.startswith("Luke 2:1-") and p.more == f"Luke 2:{int(p.ref.rpartition('-')[2]) + 1}-52" and p.text[-1] in ".?!"
    assert len(look_up("Psalm 119", 500).text) <= 500 and look_up("Esther 8:9", 10).text.startswith("9 Then the king's scribes")      # a verse is never cut, however long it is


@pytest.mark.parametrize("said, limit", [("Luke 2", 700), ("Psalm 119", 900), ("Psalm 116", 200), ("Ruth", 2600), ("Daniel 3", 1000), ("Jude", 300), ("Sirach 41", 600), ("Obadiah", 1), ("Matthew 5-7", 2600)])
def test_reading_on_brings_every_verse_once(said, limit):
    whole = look_up(said, 10 ** 6); n, vs = scripture._find(said)[0]; read, more = [], said
    while more:
        p = look_up(more, limit); read += p.text.split("\n"); more = p.more if len(read) < len(vs) else None; assert limit < 9 or len(p.text) <= limit or "\n" not in p.text
    assert [x.split(" ", 1)[1] for x in read] == [x.split(" ", 1)[1] for x in whole.text.split("\n")] == [BIBLE.verse(i) for i in vs]


def test_the_pages_of_the_rosary_are_there():
    prayers = pytest.importorskip("stasisark.prayers")
    for name, where in (m for five in prayers.MYSTERIES.values() for m in five): assert look_up(where, 9999).ref.split(" (")[0] == where, name


# ---- where does it say ...? ------------------------------------------------------------------------------------

@pytest.mark.parametrize("words, ref", [
    ("Jesus wept", "John 11:35"), ("whale's belly", "Matthew 12:40"), ("In the beginning God created", "Genesis 1:1"), ("greater love than this", "John 15:13"), ("my yoke is sweet", "Matthew 11:30"), ("vanity of vanities", "Ecclesiastes 1:2"), ("a faithful friend", "Sirach 6:14 (Ecclesiasticus in this book)"),
    ("God gave his only son", "John 3:16"), ("light shines in the darkness", "John 1:5"), ("swords into plowshares", "Isaiah 2:4"), ("Noah found grace", "Genesis 6:8"), ("honor your father and mother", "Deuteronomy 5:16"), ("Savior is born", "Luke 2:11"),      # other forms, today's names, American spelling
    ("the Lord is my shepherd", "Psalm 23:1 (22:1 in this book)"), ("a still small voice", "1 Kings 19:12 (3 Kings in this book)"), ("let there be light", "Genesis 1:3"),      # known by heart from another Bible
    ("entertained angels unawares", "Hebrews 13:2"), ("be still and know that I am God", "Psalm 46:10 (45:11 in this book)"),      # not all of it is in one verse
    ("how are the mighty fallen", "2 Samuel 1:19b (2 Kings in this book)"), ("nothing new under the sun", "Ecclesiastes 1:10"), ("C\u00e6sar Augustus", "Luke 2:1"),
    ("40 days and 40 nights", "Matthew 4:2"), ("144000", "Revelation 7:4 (Apocalypse in this book)"), ("Luke 2:7", "Luke 2:7"), ("the prodigal son", "Luke 15:11"),
])
def test_where_it_says_something(words, ref):
    found = search(words); assert found[0][0] == ref, found[:3]


def test_search_finds_what_has_all_the_words_and_the_best_first():
    found = search("swaddling clothes", 50); assert [r for r, _ in found][:3] and all("swaddling" in v and "clothes" in v for _, v in found) and "Luke 2:7" in {r for r, _ in found}
    assert len(search("Lord")) == 12 and len(search("Lord", 3)) == 3 and search("Lord", 3) == search("Lord")[:3]
    for ref, verse in search("mercy and truth", 20): assert look_up(ref, 9999).text.partition(" ")[2] == verse and re.search("merc(y|ies)", verse, re.I) and re.search("truth", verse, re.I)


@pytest.mark.parametrize("word, is_not", [("wind", "wine"), ("hear", "heart"), ("word", "worth"), ("life", "lift"), ("true", "trust"), ("Judas", "Juda"), ("Korah", "corn"), ("see", "seed"), ("cat", "cateth"), ("holy", "hold")])
def test_a_word_is_not_another_that_begins_alike(word, is_not):
    forms, _ = scripture._forms(word.lower()); assert not any(f.search(is_not) for f in forms) and all(search(w) for w in (word, is_not))


@pytest.mark.parametrize("word, others", [("speak", "speaketh spoke spake spoken speaking"), ("city", "cities"), ("love", "loveth loved loving charity"), ("sin", "sins sinned sinneth"), ("noah", "noe"), ("honor", "honour honoureth"), ("child", "children"), ("cry", "crieth cried crying"), ("today", "to day")])
def test_a_word_is_found_in_its_other_forms(word, others):
    forms, _ = scripture._forms(word); assert all(forms[-1].fullmatch(x) for x in others.split() if word != "today") and (word != "today" or forms[-1].fullmatch("to day"))


def test_search_comes_back_empty_when_there_is_nothing():
    for words in ("", "!!", "spaceship", "quantum computer", "John 22", "Luke 60", "Enoch 1:9", "Hezekiah 3"): assert search(words) == [], words


# ---- on a small ship -------------------------------------------------------------------------------------------

def test_it_is_small_quick_and_asleep_until_somebody_opens_it():
    assert scripture.FILE.stat().st_size < 1.6e6
    code = "import sys, time; t = time.perf_counter(); from stasisark import scripture as s; s.books(); assert not s._open.cache_info().currsize; t = time.perf_counter(); s.look_up('Luke 2'); print(time.perf_counter() - t)"
    assert float(subprocess.run([sys.executable, "-c", code], cwd=Path(scripture.__file__).parents[1], capture_output=True, text=True, check=True, timeout=30).stdout) < 1
    tracemalloc.start()
    try: again = scripture._Bible(); held = tracemalloc.get_traced_memory()[0]
    finally: tracemalloc.stop()
    assert held < 15e6 and again.text == BIBLE.text
    t = time.perf_counter(); [look_up(x) for x in ("Psalm 119", "Genesis", "Sirach 24", "Daniel 3", "Luke 2:1-20")]; assert time.perf_counter() - t < 1
    t = time.perf_counter(); [search(x) for x in ("the", "Lord God", "love one another", "the dove came in the evening")]; assert time.perf_counter() - t < 4
