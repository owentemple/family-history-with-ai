# The Oakhollow family

Eleven made-up people, for trying out the privacy programs. From the main folder, run:

```
python3 privacy/make_public_copy.py example/oakhollow-family.ged my-test.ged --sources
```

Seven people stay and four are left out:

| Person | What happens | Why |
|---|---|---|
| Mercy | Stays | She has no dates, but her son was born in 1846 |
| Edmund | Stays | His death has no details, but he was born in 1846 |
| Jasper | Stays | He was born in 1931, and his death has a date and place |
| Linnet, Wren | Left out | They have recent births and no death |
| Corwin | Left out | He's marked as dead, but with no year, place or source |
| Isolde | Left out | She has no dates, and her parents were born in the 1930s |

Jasper's marriage is left out too, because his wife may be living. The made-up Social Security number in Rufus's source is blacked out.
