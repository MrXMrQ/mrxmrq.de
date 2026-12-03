"""Builds the German Wordle lists api/words/de-answers.txt and api/words/de-allowed.txt.

    python3 scripts/build-wordle-de.py <ngerman> <de_50k.txt>

<ngerman>     the German word list of Debian's `wngerman` package (igerman98, GPL-2+), e.g.
              docker run --rm -v "$PWD":/out debian:trixie-slim sh -c \
                'apt-get update -qq && apt-get install -y -qq wngerman && cp /usr/share/dict/ngerman /out/'
<de_50k.txt>  the 50 000 most frequent words of German subtitles (OpenSubtitles 2018) from
              https://github.com/hermitdave/FrequencyWords (MIT):
              content/2018/de/de_50k.txt

Allowed guesses are every five-letter word of igerman98, lower case, with the letters a–z and ä, ö,
ü (words with ß are left out: the keyboard has no ß). Answers are the most frequent of those in
the subtitle list, without names, places, brands, English words, crude or hurtful words and odd
inflected forms (EXCLUDE). Run it again after changing EXCLUDE or ANSWERS.
"""

import os
import re
import sys
import unicodedata

ANSWERS = 2000  # the most frequent candidates looked at; EXCLUDE takes some of them out
WORD = re.compile(r"[a-zäöü]{5}")

EXCLUDE = set("""
adams adele adolf alice allah annas anita annie anton apple april artus asien athen bambi beate
berta betty bills billy björn blair boris bosch brite bruno bryan burma carlo carol cathy chile
china cisco cäsar dante david davis delhi devon diana doris dover dubai edgar edith elias eliza
ellen emmas erich erika erwin felix flora franz frank freud fritz georg gerda grace grimm guido
hades hagen haiti harry heidi heinz helga henry hilde homer honda horst huber hydra isaac isaak
jacks jacob jaffa jakob james japan jemen jesus johns jones josef judas julia kabul kairo karin
karla katia kenia klaus kongo korea lenin linus lisas lloyd lotte louis malmö marge maria marie
marys mekka meyer miami milan moore moses nizza obama orion oskar oscar pablo paris paula pauls
pedro peggy peter petra pippi pluto polen ralph rhein robin roger rolex santa satan seoul simon
sodom sofia sonja stasi steve sudan tanja teddy texas tibet tokio troja trump venus viola vista
volvo wales willi willy yorks zorro sankt lynch
after bands boots chips check codes cover crash crews deals drink films first flash flyer image
infos ladys level loser mails media order plans power relax rocks royal shows smart songs sound
stars story stunt swing tanks teams trend trans
arsch busen dildo ficke fickt fotze geile hoden huren inder juden jüdin koran islam lesbe luder
möpse nazis neger nutte penis pisse pisst porno russe tunte türke dänen bumst furzt kotze kotzt
amtes andre dings dritt endes flurs fünft gange halts herrn kerls kühen leibe letzt mamas manns
munde ortes papas quere quint rande rates seins sohns tages todes unsre viert weges welch wohle
zeugs zuges zweit zügen solch jener
""".split())


def main(ngerman: str, frequent: str) -> None:
    allowed: set[str] = set()
    with open(ngerman, encoding="utf-8") as f:
        for line in f:
            word = unicodedata.normalize("NFC", line.strip()).lower()
            if WORD.fullmatch(word):
                allowed.add(word)
    answers: list[str] = []
    with open(frequent, encoding="utf-8") as f:
        for line in f:
            word = unicodedata.normalize("NFC", line.split()[0]).lower()
            if word in allowed and word not in answers:
                answers.append(word)
            if len(answers) == ANSWERS:
                break
    answers = sorted(w for w in answers if w not in EXCLUDE)
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "api", "words")
    with open(os.path.join(here, "de-answers.txt"), "w", encoding="utf-8") as f:
        f.write(
            "# Deutsches Wordle, Lösungswörter: die häufigsten Wörter mit fünf Buchstaben aus deutschen\n"
            "# Untertiteln (FrequencyWords, OpenSubtitles 2018, MIT, https://github.com/hermitdave/FrequencyWords),\n"
            "# die auch in igerman98 stehen, ohne Namen, Orte, Marken, englische, derbe oder verletzende Wörter.\n"
            "# Erzeugt mit app/scripts/build-wordle-de.py (siehe docs/games.md).\n"
        )
        f.write("\n".join(answers) + "\n")
    with open(os.path.join(here, "de-allowed.txt"), "w", encoding="utf-8") as f:
        f.write(
            "# Deutsches Wordle, erlaubte Wörter: alle Wörter mit fünf Buchstaben (a–z, ä, ö, ü) aus igerman98.\n"
            "# igerman98 by Björn Jacke <bjoern@j3e.de>, https://www.j3e.de/ispell/igerman98/,\n"
            "# licensed under the GNU General Public License, version 2 or later (GPL-2+).\n"
            "# Taken from Debian's wngerman package. Erzeugt mit app/scripts/build-wordle-de.py.\n"
        )
        f.write("\n".join(sorted(allowed)) + "\n")
    print(f"{len(answers)} answers, {len(allowed)} allowed")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
