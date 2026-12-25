"""The old prayers, word for word, and the rosary in its order.

They are here so that whoever asks for an old prayer gets the real one. These are the traditional
English wordings, as Catholics in the United States pray them, and they are free for everybody. The
newer English of today's missal and catechism belongs to its publishers and stays out. Only the short
prayer from Fatima is younger than the old books. Each prayer was compared, word by word, with a book
as it stands online, and the note above it says with which. Pages 54, 75, 78 and 79 of the Manual were
read on the scan. The rest was compared by a language model that lists the differences, and such a
model can miss one: whoever has the book at hand may look again.

  Compendium  Compendium of the Catechism of the Catholic Church, 2005, Common Prayers (vatican.va)
  Adults      United States Catholic Catechism for Adults, 2006 (ccc.usccb.org)
  Baltimore   A Catechism of Christian Doctrine, No. 2, 1885 (Project Gutenberg, 14552)
  Manual      A Manual of Prayers for the Use of the Catholic Laity, Baltimore 1888, the prayer book
              that the bishops of the United States ordered (archive.org, manualofprayersf00cath)
  Lasance     F. X. Lasance, My Prayer-Book, New York 1908, and With God, 1911 (Wikisource)
  Callan      Callan and McHugh, Blessed be God, New York 1925 (Wikisource)

"Every word" means the words. Stops and capitals are set alike here, and where the old books say Holy
Ghost it says Holy Spirit, as people do today. The order of the rosary is the one in Callan and in
Adults; its pace and the numbers of the beads are StasisKit's (stasiskit/scenes/cathedral/rosary.py,
AGPL-3.0-or-later).
"""

from __future__ import annotations

import re
from typing import Any

# Compendium, every word, all three. The last one is also in Callan, there with "in the most holy Rosary".
SIGN = "In the name of the Father, and of the Son, and of the Holy Spirit. Amen."
PROMISES = "Pray for us, O holy Mother of God, that we may be made worthy of the promises of Christ."
CLOSING = "O God, whose only-begotten Son, by His life, death, and resurrection, has purchased for us the rewards of eternal life, grant, we beseech Thee, that meditating on these mysteries of the most holy Rosary of the Blessed Virgin Mary, we may imitate what they contain and obtain what they promise; through the same Christ our Lord. Amen."

PRAYERS: dict[str, tuple[str, str, str]] = {      # id: (name, when it is prayed, the words)
    # Compendium, every word.
    "sign": ("The Sign of the Cross", "at the beginning and at the end of a prayer", SIGN),
    # Baltimore, every word. Compendium too, there without the Amen.
    "our father": ("Our Father", "always", "Our Father, who art in heaven, hallowed be Thy name; Thy kingdom come; Thy will be done on earth as it is in heaven. Give us this day our daily bread; and forgive us our trespasses as we forgive those who trespass against us; and lead us not into temptation, but deliver us from evil. Amen."),
    # Compendium, every word. (Baltimore has "amongst women".)
    "hail mary": ("Hail Mary", "always", "Hail Mary, full of grace, the Lord is with thee. Blessed art thou among women, and blessed is the fruit of thy womb, Jesus. Holy Mary, Mother of God, pray for us sinners, now and at the hour of our death. Amen."),
    # Compendium, every word.
    "glory be": ("Glory Be", "always", "Glory be to the Father, and to the Son, and to the Holy Spirit; as it was in the beginning, is now, and ever shall be, world without end. Amen."),
    # Baltimore, every word but "Ghost". ("Rose again" and "is seated" are from the English of today's missal, which is not free.)
    "creed": ("The Apostles' Creed", "at the beginning of the rosary", "I believe in God, the Father Almighty, Creator of heaven and earth; and in Jesus Christ, His only Son, our Lord; who was conceived by the Holy Spirit, born of the Virgin Mary, suffered under Pontius Pilate, was crucified, died, and was buried. He descended into hell; the third day He arose again from the dead; He ascended into heaven, sitteth at the right hand of God, the Father Almighty; from thence He shall come to judge the living and the dead. I believe in the Holy Spirit, the holy Catholic Church, the communion of saints, the forgiveness of sins, the resurrection of the body, and the life everlasting. Amen."),
    # EWTN, Prayers of Fatima, every word; it ends without an Amen. It is from 1917, so the old books do not have it.
    "fatima": ("O my Jesus", "after each decade of the rosary, as many do since Fatima in 1917", "O my Jesus, forgive us our sins, save us from the fires of hell; lead all souls to heaven, especially those in most need of Thy mercy."),
    # Callan, every word. (The Compendium has one more "hail", before "our life".)
    "hail holy queen": ("Hail, Holy Queen", "at the end of the rosary, and at the end of the day", "Hail, holy Queen, Mother of mercy, our life, our sweetness, and our hope. To thee do we cry, poor banished children of Eve; to thee do we send up our sighs, mourning and weeping in this valley of tears. Turn then, most gracious advocate, thine eyes of mercy toward us; and after this our exile show unto us the blessed fruit of thy womb, Jesus. O clement, O loving, O sweet Virgin Mary."),
    # Adults, every word. (With the Compendium only the part from "And the Word was made flesh" on was compared.)
    "angelus": ("The Angelus", "at six, at noon and at six again, when the bell rings", f"The Angel of the Lord declared unto Mary, and she conceived of the Holy Spirit. (Hail Mary)\nBehold the handmaid of the Lord: be it done unto me according to thy word. (Hail Mary)\nAnd the Word was made flesh, and dwelt among us. (Hail Mary)\n{PROMISES}\nPour forth, we beseech Thee, O Lord, Thy grace into our hearts, that we, to whom the Incarnation of Christ, Thy Son, was made known by the message of an angel, may by His Passion and Cross be brought to the glory of His Resurrection; through the same Christ our Lord. Amen."),
    # Manual, pages 78 and 79, every word; the last part, from "O God" on, is Lasance's (With God). What Compendium and Adults print is newer and not free.
    "regina caeli": ("Regina Caeli", "instead of the Angelus, from Easter to Pentecost", "O Queen of heaven, rejoice, alleluia. For He whom thou didst merit to bear, alleluia, hath arisen, as He said, alleluia. Pray for us to God, alleluia.\nRejoice and be glad, O Virgin Mary, alleluia. For the Lord hath risen indeed, alleluia.\nO God, who didst vouchsafe to give joy to the world through the resurrection of Thy Son, our Lord Jesus Christ, grant, we beseech Thee, that through His Mother, the Virgin Mary, we may obtain the joys of everlasting life; through the same Christ our Lord. Amen."),
    # Compendium and Adults, every word.
    "memorare": ("The Memorare", "when help is needed", "Remember, O most gracious Virgin Mary, that never was it known that anyone who fled to thy protection, implored thy help, or sought thy intercession, was left unaided. Inspired by this confidence, I fly unto thee, O Virgin of virgins, my Mother. To thee do I come, before thee I stand, sinful and sorrowful. O Mother of the Word Incarnate, despise not my petitions, but in thy mercy hear and answer me. Amen."),
    # Edward Caswall's English of 1849, as Lasance prints it (With God), every word.
    "star of the sea": ("Ave Maris Stella", "in the evening, on the feasts of Mary, whom sailors call Star of the Sea", "Hail, thou Star of ocean,\nPortal of the sky,\nEver Virgin Mother\nOf the Lord most high.\n\nOh, by Gabriel's Ave\nUttered long ago,\nEva's name reversing,\nEstablish peace below.\n\nBreak the captive's fetters,\nLight on blindness pour,\nAll our ills expelling,\nEvery bliss implore.\n\nShow thyself a Mother,\nOffer Him our sighs,\nWho for us Incarnate\nDid not thee despise.\n\nVirgin of all virgins,\nTo thy shelter take us;\nGentlest of the gentle,\nChaste and gentle make us.\n\nStill, as on we journey,\nHelp our weak endeavour,\nTill with thee and Jesus\nWe rejoice for ever.\n\nThrough the highest heaven,\nTo the Almighty Three,\nFather, Son and Spirit,\nOne same glory be. Amen."),
    # Manual, pages 81 and 89, every word but "Ghost".
    "come holy spirit": ("Come, Holy Spirit", "before beginning something", "Come, Holy Spirit, fill the hearts of Thy faithful, and kindle in them the fire of Thy love. Send forth Thy Spirit, and they shall be created, and Thou shalt renew the face of the earth."),
    # Baltimore, every word.
    "grace": ("Grace before meals", "at table", "Bless us, O Lord, and these Thy gifts, which we are about to receive from Thy bounty, through Christ our Lord. Amen."),
    # Lasance (My Prayer-Book), every word but "Ghost". It closes Compline, the Church's night prayer; the Manual has it on page 75, a few small words apart.
    "night": ("A prayer for the night", "last thing, for a house and everybody in it", "Visit, we beseech Thee, O Lord, this habitation, and drive far from it all the snares of the enemy; let Thy holy angels dwell herein, to keep us in peace, and may Thy blessing be always upon us. Through our Lord Jesus Christ, Thy Son, who liveth and reigneth with Thee, in the unity of the Holy Spirit, one God, world without end. Amen."),
    # Manual, page 54, and Baltimore, every word. (Compendium and Adults have a version with "because of Thy just punishments". No old book was found that has it, so it may not be free.)
    "contrition": ("Act of Contrition", "by somebody who is sorry", "O my God, I am heartily sorry for having offended Thee, and I detest all my sins, because I dread the loss of heaven and the pains of hell, but most of all because they offend Thee, my God, who art all-good and deserving of all my love. I firmly resolve, with the help of Thy grace, to confess my sins, to do penance, and to amend my life. Amen."),
    # Compendium, every word.
    "eternal rest": ("Eternal Rest", "for those who have died", "Eternal rest grant unto them, O Lord, and let perpetual light shine upon them. May they rest in peace. Amen."),
}
ALSO = {"lord's prayer": "our father", "pater noster": "our father", "ave maria": "hail mary", "ave": "hail mary", "gloria": "glory be", "doxology": "glory be", "credo": "creed", "salve regina": "hail holy queen", "salve": "hail holy queen", "o my jesus": "fatima",
        "regina coeli": "regina caeli", "queen of heaven": "regina caeli", "ave maris stella": "star of the sea", "veni sancte spiritus": "come holy spirit", "holy spirit": "come holy spirit", "meal": "grace", "compline": "night", "sorry": "contrition", "requiem": "eternal rest", "dead": "eternal rest", "departed": "eternal rest"}

# The names are the usual ones; Compendium has the same twenty in the same order. Each with the place in the Bible that tells it, or that
# the Church reads with it: the Bible does not tell of the last two, and their passages are from the Mass of the Assumption, 15 August.
MYSTERIES: dict[str, tuple[tuple[str, str], ...]] = {
    "Joyful": (("The Annunciation", "Luke 1:26-38"), ("The Visitation", "Luke 1:39-56"), ("The Nativity", "Luke 2:1-20"), ("The Presentation in the Temple", "Luke 2:22-38"), ("The Finding in the Temple", "Luke 2:41-52")),
    "Luminous": (("The Baptism of the Lord", "Matthew 3:13-17"), ("The Wedding at Cana", "John 2:1-12"), ("The Proclamation of the Kingdom", "Mark 1:14-20"), ("The Transfiguration", "Luke 9:28-36"), ("The Institution of the Eucharist", "Luke 22:14-20")),
    "Sorrowful": (("The Agony in the Garden", "Luke 22:39-46"), ("The Scourging at the Pillar", "Mark 15:6-15"), ("The Crowning with Thorns", "Matthew 27:27-31"), ("The Carrying of the Cross", "Luke 23:26-32"), ("The Crucifixion", "Luke 23:33-46")),
    "Glorious": (("The Resurrection", "John 20:1-18"), ("The Ascension", "Acts 1:6-11"), ("The Descent of the Holy Spirit", "Acts 2:1-13"), ("The Assumption", "1 Corinthians 15:20-27"), ("The Coronation of Mary", "Revelation 12:1-6")),
}
ORDINAL = ("First", "Second", "Third", "Fourth", "Fifth")


def find(said: str) -> str | None:
    """'the Our Father', 'salve regina', 'something for the night' → an id."""
    s = re.sub(r"[^a-z' ]+", " ", said.lower().replace("’", "'")).strip().removeprefix("the ").removeprefix("a ").strip()
    if s in PRAYERS: return s
    if s in ALSO: return ALSO[s]
    for id, (name, _, _) in PRAYERS.items():
        if re.sub(r"[^a-z' ]+", "", name.lower()).removeprefix("the ") == s: return id
    for key in sorted([*PRAYERS, *ALSO], key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", s): return ALSO.get(key, key)
    return None


def rosary(which: str) -> dict[str, Any]:
    """Every step of it, with the words, the seconds it takes and the bead it is prayed on.

    Beads are numbered along the string: 0 the crucifix, 1 a large bead, 2 to 4 small ones, 5 large;
    then five times ten small beads with a large one between the tens, and the medal at the end.
    """
    p = lambda id: PRAYERS[id][2]
    out: list[dict[str, Any]] = []
    def step(name, words, seconds, bead, part=0): out.append({"name": name, "words": words, "s": seconds, "bead": bead, "part": part})
    step("The Sign of the Cross", SIGN, 6, 0); step("The Apostles' Creed", p("creed"), 40, 0); step("Our Father", p("our father"), 20, 1)
    for i in range(3): step(f"Hail Mary, {i + 1} of 3", p("hail mary"), 15, 2 + i)
    step("Glory Be", p("glory be"), 11, 4)
    for d, (mystery, where) in enumerate(MYSTERIES[which]):
        large = 5 + 11 * d
        step(f"The {ORDINAL[d]} {which} Mystery", mystery, 7, large, d + 1); step("Our Father", p("our father"), 20, large, d + 1)
        for i in range(10): step(f"Hail Mary, {i + 1} of 10", p("hail mary"), 15, large + 1 + i, d + 1)
        step("Glory Be", f"{p('glory be')}\n{p('fatima')}", 21, large + 10, d + 1)
    step("Hail, Holy Queen", p("hail holy queen"), 35, 60, 6); step("Pray for us", PROMISES, 7, 60, 6); step("Let us pray", CLOSING, 25, 60, 6); step("The Sign of the Cross", SIGN, 6, 0, 6)
    return {"mysteries": which, "names": [{"name": m, "where": w} for m, w in MYSTERIES[which]], "steps": out, "seconds": sum(s["s"] for s in out)}
