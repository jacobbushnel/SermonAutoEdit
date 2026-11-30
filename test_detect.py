from detect import bounds_from_words
def mk(text, t0, dt=0.4):
    return [{"word": w, "start": t0+i*dt, "end": t0+i*dt+0.3} for i, w in enumerate(text.split())]
sermon = mk("today we talk about grace " * 80, 100)           # ~ 100-260s
w = (mk("The Gospel of Christ praise and honour to you lord jesus christ", 50)   # earlier sung response (misheard)
     + mk("praise and honor to you Lord Jesus Christ", 90)                       # the song
     + sermon
     + mk("church of jesus christ what gifts have you brought for your lord", 400)
     + mk("praise and honor to you lord jesus christ", 500))                      # after: must be ignored
print(bounds_from_words(w, 600))   # expect ~ (93.6, ~399.7)
try: bounds_from_words(sermon, 600)
except RuntimeError as e: print("ok raises:", e)

# song sung twice back-to-back: start must land after the second
w2 = (mk("praise and honor to you lord jesus christ", 90) + mk("praise and honor to you lord jesus christ", 96)
      + sermon + mk("church of jesus christ what gifts have you brought for your lord", 400))
st, en = bounds_from_words(w2, 600); assert 99 < st < 100, st
# echoed end phrase before the song must be ignored
w3 = mk("church of jesus christ what gifts have you brought for your lord", 5) + w2
st, en = bounds_from_words(w3, 600); assert en > 399, en
print("PASS")

# SPOKEN response: pastor cue, then the response said aloud (no silence), then a
# prayer with a 7 s pause in it. Start must follow the spoken response, not the pause.
cue = mk("the gospel of christ", 100)
resp = mk("praise and honor to you lord jesus christ", 102)           # ends ~104.9
prayer = mk("almighty god we thank you", 106) + mk("for your word and spirit", 114) + sermon
w4 = cue + resp + prayer + mk("church of jesus christ what gifts have you brought for your lord", 700)
first_word_after = lambda a, b: next(x["start"] for x in w4 if x["start"] >= a)
st, en = bounds_from_words(w4, 900, refine=first_word_after)
assert 105 < st < 106.5, st          # right after "...Jesus Christ", before "Almighty"
st2, _ = bounds_from_words(w4, 900)  # even without refine: not the later 7 s pause
assert st2 < 107, st2
# SUNG response (not transcribed): cue, ~14 s of nothing, then the prayer
w5 = (mk("the gospel of christ", 100) + mk("almighty god we thank you", 116)   # 14 s untranscribed song
      + mk("for your word and spirit", 124) + sermon
      + mk("church of jesus christ what gifts have you brought for your lord", 700))
st, _ = bounds_from_words(w5, 900)
assert 115 < st < 116.2, st          # lands at the end of the song gap
print("PASS")
