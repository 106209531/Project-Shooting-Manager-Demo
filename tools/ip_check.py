"""Check that no name in the game data matches a well-known name from another game.

    uv run python tools/ip_check.py

Every name in data/ (agents and their abilities, maps, weapons, shields, teams, players,
sponsors, events, tournaments) is split into words; each word, and the whole name, is
compared with a list of names from well-known shooter and hero games (CLAUDE.md
section 2). The list is stored as SHA-256 hashes so those names never appear in this
repository. Exit code 1 means a match was found and must be renamed (or, for a common
English word used in an unrelated way, reviewed and added to ALLOWED with a reason).
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parents[1] / "data"
WORD = re.compile(r"[a-z0-9]+(?:[/'][a-z0-9]+)?")
#: Names fields to scan in each file (other fields are numbers, ids, or references).
NAME_FIELDS = ("name", "handle", "tag")

#: SHA-256 of lowercase names from other games (agents, heroes, legends, maps, weapons).
BLOCKED = frozenset(
    {
        "0e062e4c2ee475679d9cfd9cd30c295dec2a0eb7a02ffb0c5b239d2617022a8a",
        "7c0ea37f8baaead4a586fb30f525d425904e6ddc07f082141f7b20908a9350a4",
        "24d4b96f58da6d4a8512313bbd02a28ebf0ca95dec6e4c86ef78ce7f01e788ac",
        "41dda3b2113b5898b198b5da0bf34574b271b6a0e6511f16aa7f7458e487bd51",
        "092136e376e17ab5843512b0633bcbf7ded1e5053db3335ac42a13b256075c65",
        "8b24c193ed08331c15c655f36bc032f7e0e101128ef0f7bd96500069d1898ca8",
        "5e3d4aff3b986d4e8ef54c5a2418b2c2785c4b05ea9dc8e9c39c2c4acabac953",
        "037d390cd4ef796e5d75407fa72cc4708aa8a1ba3c36ed88db6fd3a441b68503",
        "f02528abcb4e145144814b783ccbad050ceb8037173aad648f9edff9066d5bbd",
        "693b286515bd1dd00865e7b60e4e53556537bbe4b1cc90ab608d94eb7c56fdc6",
        "5b0655245a6f625aed35d1bd14baca46fe8ec8cae17fd323a12669349d0fa031",
        "c5508df96097559eba53e0301aaf688926e0c3c6c5568883defcc6823b6c9e3f",
        "6e0035d2bef4bbdfd2832d9819260a0182ec56478e9b3e662caaeac4b80abd56",
        "a1c509df21cec49af6685ab8e3dbad60dfcb037cc0ab3b0b52c612f2ae6ecca4",
        "f08dd851c430f52f3fbe9692678a2e2c3cf9009035a13a5cf080ce9ed2125ce9",
        "2b8b3644ac7e9a7db891504e3d4bdb9bf1664317add2647d8ab5315960828302",
        "2e02fd39b865c1f21791c46d1f651a636dbb10a60501d49c75ca5a821cdca293",
        "7e92c11499fd4106a899eeb457db8277bd6f09dd29e683f33ae704e12fa29cae",
        "5db6c5772473e0b01be451fe33c85f128fd1e6ab33c9519a13b177b0a2fd8d54",
        "a6fd94999bb0c73f617cfa2e0fee88737f8df32118b556d461f14e0072a305ae",
        "7d8a8aa1271c24df7c5670390749875f15743c2199852794134b311d432b3338",
        "5aa7ae42bb3078ad03a392a9bfb9cfecec614c64c2ca83da298ede69430e574d",
        "5e1ecee06a7fc06f305ae5c12acfe7a7f67b8ece7af76932ed3afab00c3c6921",
        "27d9812ed83c1d618bf297e8a45a85d361bf9969eb9c75cf3ac9d6fb16e43338",
        "ff14ed763cecc727c685c88b365e4c935afa5e391020d212ca6c5435b4c4502c",
        "b7e45185fb8fc9870f5885b4f969d7c27eb6e94b0f36cf2fe165222dd475f234",
        "0e1637f032b1ffc7b9a4fd33fcbb1d5134c1fd4eaef74fe896a1ed9217c48a8f",
        "b002a634647c3350c37b15a376bae6867d9034e9aa36a06002e3e335229c91db",
        "9e8c9731465cd632d80ddde8c890cad83b8c96c336e1cb68471bd4e299f8e880",
        "c28b01e74dbf131ead30474da6b5cc0a07dcf9c98bfe8e7cf25aa33b3df48a56",
        "41a01f9945b8b394953d4d44a1522eb9c7654c7fc86a572b71fc63408e854440",
        "2c3f4fde27842bdebcc15a6b2d5cbc6cb928fc11104e41acb3ccc2a645f70174",
        "da2f073e06f78938166f247273729dfe465bf7e46105c13ce7cc651047bf0ca4",
        "c9d22bd28f57026a1648aa12686fc28e5d5f0c39d37a26eee32d3cb005a8584a",
        "4f6c0efa1a0f9935d690952daeb37c167e7732678bd34eca7503833ca53893ea",
        "7c4483cece55839512ff59ae2c600d8deef24e91b31d76b11b2daf1fdaec87c2",
        "901a0d4c0ebbcae9b5dcac7db8d2d2b346d60e89b3b0800c9e80092deb907e32",
        "0b7a461fefbb68e518e51884369a4b88baffdb40b7e578921f3f88649ebc6494",
        "abb32701117d50a93f8ffb60e801097d8a18d0a75ba7f7a327d50103cb50278e",
        "86f50002b43d2c42d2380b84c4ce39671d7eef03048383aacf6842d4cdfd52cc",
        "092c79e8f80e559e404bcf660c48f3522b67aba9ff1484b0367e1a4ddef7431d",
        "009978b8c24f47f63fbbf3cd8fb774ba7e20c5586c5998c74cfd3c448173dada",
        "c7935748bd98de23e6ed5e5bed9bfa043ff6bc0053e304ba2410f8751b22dd05",
        "f44faea484e767ed42f00a8c423239332e496eeee879cd7b8483910545875ee1",
        "125c521a95b22c848b64c5b39ab73a5b8808089dbe4d2d531ea3a7772f337a6a",
        "82f2acfff065dc395b567a5026ecc44b22adbeba0f91b9918553ef4ff26188ed",
        "f4e428fb41927b88955b73c39f92ef3b91acd00756b01450caf0a14fd1826318",
        "ead6ef03d61ee60c533d6d450c50a1e559a8a37f6b796a4094cd0dac6b744428",
        "91ad0ddb5c2827e4a147dc4a788bf53cf184fa314b1d6fc7c8567d0d5c2fa417",
        "dde6e8974b46a1eddcd7ea3bbb899342f48cad896b47275a6f806062ec5ca14c",
        "ca95588b944082939388c66f65ff637c44fcb68dba9207dd2c1d99c7b0a04112",
        "c1d64b2d4cb30f1be788cc4d246ddd9fc1fe85a3eb3a85a3de33829dfaf6ce7d",
        "04a69d8da302ef4efbe84fa115e688a02e70a772500ba0e22e673467da47da11",
        "4726a1bce9706083939a56b88b657a4c6fe83d9ae0543889df2938517ed1e4f5",
        "bb2931b8e451760e93f0390e41d43c188bee76f23c50521da3a77b8b7293b993",
        "f04ce6e044fbbb9f53fec9c788fdd91b001701e936425d9983bd409e5df9151d",
        "f8a8f21a3505b68568afbef2a7ea3c4a9118e5fc8097099ca07fb39fe919ee1d",
        "e0e4548df88a35d5854d052281c5deedad16f286f82cb2c23f2f9dea494834ac",
        "318e7c73bb60cb58fc1940dffc555123a130e647f379907f62f01909c3132278",
        "10e86c6514d40f2a3e861b31847340ee8c8ed181029a17b042f137121d28863e",
        "96f661c36bd54000c76411c6301f6284196a01d562b4ca82c884af9385465a76",
        "a50128d59f482a86171394eb7a2d1824df7c5d2788c4b2cbc5600ead757d5fd9",
        "7f9de893fe6f8c696d418a13f9840ade8fb5f6fcf4a9086b9d817de6eb580591",
        "6a8055d7333b8196276de71b36f41a375b8c87ab6da9cff5432d1e9db49e47c7",
        "d02ff4fee85f3dd0e75232e16f8c00ce5695a9d70a74bb54ead17e4bb7c514c2",
        "79eebb1dfa182ee126fd005418dad7f9f3f4af1f3a183bb1a9e5a887e6b2c757",
        "6038ac4d789347a54e09f7f4e1103733da8ebbf5cdb29b2834d3ccecb2dac7aa",
        "fdc64e4407ca6283737805a25b2909d823d9b263e1ce6c0530143af418830103",
        "516584071d628a04e5bb8e7ac7d7b16a740cb6d4c19848198670b2164bfc212f",
        "691e071d03501632cde9609a6280ec023319f750d7e8d418faf1f5525f998f73",
        "486004781ee0bdd22b577e016be90640ebfd9f1370ac6efe4a52c4410af93cd4",
        "6013de0381f648b7f21518885c02b40b7583adfb33c6d9b64d3aed52c3934798",
        "3bd2efd7bbd6f3efbe72c7f3b2cb066456d85704f61078928e5d997688fb2758",
        "aae5be5f6474904b686f639e0fcfd2be440121cd889fa381a94b71750758345e",
        "279a4f0535b859679415d4bffdd651fe0c1dd593277f5660a70ef9078ff8dba7",
        "a802105372875d565903d1ed9be84da76f40159c9034d2ba13a08dfd143a134e",
        "0643cf8d1622c922f5cada3af0a76edc36a7ab2619e26b1c64597d52315547a2",
        "7717a57ec3d7fb939eff71741ceca0a01808b7b6ea01edb40b9b7facf5a061cf",
        "4d51fd998fd3a724c06ab00bb151c13a45de268c22cb4f088d826dc260f06218",
        "b20459ab886e03b9a00f952b4e2adc167f9af9b53b0909860e9c58c2f1cecd60",
        "589d994c3670b2e809ef74386227cf00b1d142ecb4e9a7fc47b7b504b2cc9feb",
        "1b6405d1ef5a816105210b20a8f0fc129869a25876e45c0891e4f6d972bf74c2",
        "1f73a018e9a6e20badb6778ec572a846ac81ec2bbce4217b3f88060ea60edb0b",
        "6a2bd7cd5ccf307fb0d3e69781f74010c450188b12f2b9995794a7ed985dca55",
        "837246b0a01af62516490e41738ded6e7d3b0095b5513ffe20a77270860cebe8",
        "52f3141f5cb06025c96c6794e35f5611a578919d0deb4d934136acaba06d4b82",
        "e2f26e98726bde0e9a893dda21a7cede7fe27f9221922aab442feae55af04d0b",
        "06e55b633481f7bb072957eabcf110c972e86691c3cfedabe088024bffe42f23",
        "dff177a6446e5a1feb8e5fe60a0d45a428f87a61c1aaeb589bfce7f583e395e5",
        "31c74d4639ab2f1477eeab8c319fe796acf0036ab7fc6495e62fb71460e23c35",
        "267fc9a61b055dab6cbd50842c77a63820061acdd7cbec6bd9573b4c94d13687",
        "0e43650b148e1557def21ef7ae16ebd8f7c21ccfa676e0d9f64e042681855970",
        "26e3b2a5dc54dd5812fe7e6917172e2c9a70c72a0f5d2e97a5b8eb90434b7ffa",
        "3bb68de60f56156655a2a70e606892edda3e2f2fc57b482bfe3ef1c5263db5b6",
        "983afd67726968d8226029cf0ce242eebcb4bba789b3b976889243e756bc0233",
        "03a8f0dd8edb33781a836ac497800b5f9c5c47c2ddbfd0f89581140589725a85",
        "470f75bd5316d090729657b103728c14ed6b003d5be5eb1beefd29e485e8e968",
        "8fcc961302691ef9a9db91d0da39b2fe817fc26a3b2fafd081b01dc03f0378ec",
        "ca1bb9496db7a15fb2eea3a69e80063db9c5f1cb02da2971ef5522dca0321af3",
        "f93f6d73fc1db319ca350eabc6be9df503ae8a2acdda20392b6e60d4bc04c9de",
        "a8261baa34930f15dda837cd188cfa22722d4c8301941a0b265baff0b76263fb",
        "fc8db96bab2a414d1db52c4177a15d3e292fb9d4354d0992f29bfc3f4715825e",
        "f1a679f067d3b1f0d817f4abc26d2f0d04ac107449a70df570f31326a74e2b6d",
        "baf1f24970f312d4c98cd8138be1a8312817532fcd3d4b30a9feafe6789f864d",
        "39e99aa3ca8d405a122b8c92c14bbe69e08c61fade009846f56b218410cbb84c",
        "fccda8faefebb2ec17684836d4dd8793011ea79da7244e0e04d2460bef080e3c",
        "6737d509c9aab5ca5ff05365d1235205760f460b06de83a4b4af9b44d0629104",
        "7e5d4325a44714fc86a9b6989e41e966a7297bfe7e913c15fb9ab19588e33d61",
        "bc1227ae633ceb146d19d0e646ff90058cc3a2cc8679c458eb8c3ff3c3f6a818",
        "7c05112240adc48cc0db5f93ce9b9ddfd8a60d11fcc252e18835b0d23ae21405",
        "07672b212369f416dc3505dcba04f379ff39de0d0db31536e57dae76486b5000",
        "38de90475bb334fb3dea5d54f250500aba60fe2c6158115d342b06bcb46e39bf",
        "52ccfa65ffd81164cd44dab9239026c44e5389f6fc5d336b0dd68b30205dc603",
        "cb4032a0d576f861a251323a1ae3d6fe626a684cb2aec0d667ddc711d8818ce4",
        "e0c08c2b1f538cd00a812dee98b85fb52a7473b19c019da09ce539b3719a6805",
        "d7af574cd5554063fc8e3d3240eda21381edbb739aa9432ec962316f89d7acb6",
        "d333a72e246edddeae2d81e6d325d58eff5dda7e248b4baa34986d59b0be135b",
        "8c7ad921eb8dd3697c98e3b04c00b7bafd3f78780457867775e57b26d2280946",
        "798552d3924a30ba1defcdd9c1619ec2faaabe3b3e345806ca9458033b535b7b",
        "ad1a64057f9ab34fecfe3f4ee78660bb0316dbda9370581ffbeb1e8bddf3d598",
        "781e1ba88473ef026d6d0ce6b0bd391d9952a9f2f526d6a4b796a083ed19e698",
        "0829103205fbe7963996bfacbaeaab326bb8eded5bd97e9b677f7c05fbe44b5b",
        "61c3245d697a74633e69f1834981428b89d64038bf727f4cd54ea4c83fc54d1a",
        "3f9276baaab869c7f05552d62e20167465b6ec985815856c32cac9a59d5680cf",
        "8d92e81f4f8163fad6586d79877d8743ed69013540228329f2945d6eac60f4dc",
        "1e6243a2b17026f8b37bdaa6db841aa1d68733ac98dce46ef9aee051f38c1772",
        "116f54c41d0405dbb10e7b04ebc31e262a5b8c85c1233fcf36eaee344d91ae58",
        "8a4262979b06fa58a105b926c7f6def0a0cd3b70b4c5321f06792879053b4366",
        "6cf28fed21c2c6c43fc39781fcbb2340a36d4633fb830f203015cb78978b15b6",
        "12a9ecdb4df5e7fc6eb99bed6a14e4cc740cf4b5b97a8540c85906c9afb07d6d",
        "69c058e417e69c7355ed14427e430833ac18468aa4e0c9e834445cb1a9d56fe1",
        "352c00e4c6860a34dd5dd17e338af9386b8485026a50ce45bc6c737609616303",
        "e5a559c8ce04fb73d98cfc83e140713600c1134ac676d0b4debcc9838c09e2d7",
        "cb9bdb0732913b29123546b8f52b557a624c6902c47edd9f159694ba1202da09",
        "895d1ba9ca06739e53361d66a06042cdc037ef6d8db8056d38e3aca23c1c9644",
        "f664557ba2c09f974bf51ce57c86bd21d19f0147f6e2e50208e9d92368b284b3",
        "cdbfa89a96e0a6c3ba130c2bb8316aa7e59923cb3f42514209bbaf5979135f3a",
        "5844f4c2c56f12a5727efa011af727d8b1ccb5eeeff68c06841a7f8355d1b45b",
        "790f3ab6733217ef65ee8e9d42e664afc4c9943025e62a38c63de999af0f4d94",
        "ea66f06bd8d37bbf7f74fcf064cd23af4aa104eadb0aa13684484b88a7e1c202",
        "28ca48ae89e86fd2d4ba5510c187bdd832f89c6cdc40651585b7df677117a45a",
        "63c6fca66b51fc144e2a27379d5373afc3feab83a980e822b55f4a10b61c701b",
        "114bf8768c9ee1297706c55de2f12987df9883fc8db40fa871836a2d3200834c",
        "dfa4d778f1fa49117dfe2d50088291401a9d0767348ade35c88ad63bd945f280",
    }
)

#: Words that match the list but are ordinary English, used here in an unrelated way.
#: Each entry: word -> why it is fine. Keep this list short and reviewed.
ALLOWED: dict[str, str] = {}


def digest(word: str) -> str:
    return hashlib.sha256(word.encode()).hexdigest()


def names(node: Any, where: str) -> Iterator[tuple[str, str]]:
    """(place, name) for every name field anywhere in a JSON document."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in NAME_FIELDS and isinstance(value, str):
                yield f"{where}.{key}", value
            else:
                yield from names(value, f"{where}.{key}")
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from names(item, f"{where}[{index}]")


def matches(name: str) -> list[str]:
    lowered = name.lower()
    words = {lowered, *WORD.findall(lowered)}
    return sorted(w for w in words if digest(w) in BLOCKED and w not in ALLOWED)


def scan(folder: Path = DATA) -> list[str]:
    problems: list[str] = []
    for path in sorted(folder.rglob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        for where, name in names(document, path.relative_to(folder).as_posix()):
            found = matches(name)
            if found:
                problems.append(f"{where}: {name!r} matches {found}")
    return problems


def main() -> None:
    problems = scan()
    for line in problems:
        print(line)
    print(f"{len(problems)} name(s) to review")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
