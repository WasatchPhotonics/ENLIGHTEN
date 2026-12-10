import platform

from wp_enlighten.EnlightenFeature import EnlightenFeature

class EmojiFeature(EnlightenFeature):
    """
    This class was created after discovering that some unicode characters, though
    valid in Python, crash Qt. The issue may be otherwise solveable via some magic
    flag in the environment, or CSS, or Qt properties, but I haven't found it.

    @see https://en.wikipedia.org/wiki/Apple_Color_Emoji
    """

    def __init__(self, ctl):
        super().__init__(ctl)

        self.is_mac = "macOS" in platform.platform()

        self.emoji = {}
        for char, name in [ ("📋", "clipboard" ),
                            ("⏩", "fast-forward" ),
                            ("🎄", "christmas" ),
                            ("🎃", "halloween" ),
                            ("☘️",  "shamrock" ),
                            ("❤️",  "heart" ),
                            ("🎉", "party" ),
                            ("🦃", "turkey" ),
                            ("🐰", "easter" ),
                            ("🟢", "rssi" ),
                            ("✌️", "peace" ) ]:
            self.emoji[name] = char

    def get(self, name, default="*"):
        if self.is_mac:
            return default

        return self.emoji.get(name, default)
