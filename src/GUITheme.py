# coding=UTF-8
#
#   File        :   GUITheme.py
#
#   Author      :   GeeHB
#
#   Description :   Themes management
#
#from ctypes import CField
from enum import IntEnum, auto
from typing import Any

from GUIConsts import DEFAULT_FONT_NAME, DEFAULT_FONT_SIZE

# Ligthning of colours
#
COLOUR_LIGHTENING_STRONG:int = 70
COLOUR_LIGHTENING_SOFT:int = 55
COLOUR_LIGHTENING_SLIGHT:int = 45

# IDs of colours used by app.
#
class colourID(IntEnum):
    ID_TB_BK = 0
    ID_TB_BORDER = auto()
    ID_TB_TXT = auto()
    ID_CANVAS_BK = auto()
    ID_FRAME_BORDER = auto()    # Frame borders and bkgrnd
    ID_FRAME_BK_EVEN = auto()
    ID_FRAME_BK_ODD = auto()
    ID_BK_FILENAME = auto()
    ID_DEFAULT_TXT = auto()  # Text colours
    ID_ORIGINAL_TXT = auto()
    ID_OBVIOUS_TXT = auto()
    ID_ERROR_BK = auto()        # Wrong value
    ID_ERROR_TXT = auto()
    ID_SEL_CREATE_BK = auto()      # Selected text and bkgrnd - edition
    ID_SEL_CREATE_TXT = auto()
    ID_SEL_SOLVE_BK = auto()      # Selected text and bkgrnd - solving
    ID_SEL_SOLVE_TXT = auto()
    ID_PROGRESS_ARC_BK = auto()   # Filled arc for found numbers
    ID_TAG_1 = auto()
    ID_TAG_2 = auto()
    ID_TAG_3 = auto()
    ID_TAG_4 = auto()
    ID_COLOUR_COUNT = auto()    # Last item for themes
    ID_SEL_COL_LINE_CREATE_BK = ID_COLOUR_COUNT         # highlighting col & line for selected element
    ID_SEL_COL_LINE_SOLVE_BK = ID_COLOUR_COUNT + 1
    ID_SAME_VALUE_CREATE_BK = ID_COLOUR_COUNT + 2       # Show same value
    ID_SAME_VALUE_SOLVE_BK = ID_COLOUR_COUNT + 3
    ID_PROGRESS_ARC_TXT = ID_COLOUR_COUNT + 4

#  Themes with colours in RGB
#

DEF_THEME_NAME = "One Light Heavy"

# Dict. of themes
#
colourThemes = {
    "Kosmos" : {
        "fonts" : {
            "canvas" : {
                "faceName" : "Helvetica",
                "size" : 30,
                "weight" : "bold",
            },
            "messages" : {
                "faceName" : "Helvetica",
                "size" : 12,
            },
        },
        "colours" : [
            (53, 57, 68),
            (83, 86, 93),
            (216, 187, 204),
            (53, 57, 68),
            (53, 57, 68),
            (54, 80, 101),     # even
            (36, 40, 53),      # odd
            (216, 187, 204),
            (216, 187, 204),    # Def. text
            (234, 150, 69),
            (135,220,127),
            (238, 172, 178),    # Error bkgrnd & txt
            (138, 44, 53),
            (83, 86, 83),       # Selected bkgrnd & txt
            (216, 187, 204),
            (83, 86, 83),       # Selected bkgrnd & txt for solving
            (216, 187, 204),
            (54, 80, 101),       # Filled arc
            (0,255,0),
            (255,255,0),
            (0,0,255),
            (255,0,0),
            ],
    },
    "One Light" : {
        "fonts" : {
            "canvas" : {
                "faceName" : "Source Code Pro",
                "size" : 28,
                "weight" : "light",
                "italic" : "true",
            },
            "messages" : {
                "faceName" : "Helvetica",
                "size" : 12,
                "weight" : "bold"
            },
        },
        "colours" : [
            (235, 235, 236),
            (201, 201, 202),
            (80, 88, 104),
            (250, 250, 250),
            (250, 250, 250),
            (239, 239, 240),
            (202, 202, 202),
            (220, 220, 245),
            (80, 88, 104),
            (192, 132, 83),
            (104,160,91),
            (238, 172, 178),    # Error bkgrnd & txt
            (138, 44, 53),
            (212, 219, 244),    # Selected bkgrnd & txt
            (250, 250, 250),
            (253, 164, 231),    #(177, 241, 210),    # Selected bkgrnd & txt for solving
            (250, 250, 250),
            (202, 202, 202),       # Filled arc
            (0,255,0),
            (255,255,0),
            (0,0,255),
            (255,0,0),
            ],
    },
    "One Light Heavy" : {
        "fonts" : {
            "canvas" : {
                "faceName" : "Source Code Pro",
                "size" : 30,
                "italic" : "true",
            },
            "messages" : {
                "faceName" : "Helvetica",
                "size" : 12,
                "weight" : "bold"
            },
        },
        "colours" : [
            (235, 235, 236),
            (201, 201, 202),
            (80, 88, 104),
            (250, 250, 250),
            (250, 250, 250),
            (239, 239, 240),
            (202, 202, 202),
            (220, 220, 245),
            (80, 88, 104),
            (192, 132, 83),
            (104,160,91),
            (238, 172, 178),    # Error bkgrnd & txt
            (138, 44, 53),
            (212, 219, 244),    # Selected bkgrnd & txt
            (250, 250, 250),
            (253, 164, 231),    #(177, 241, 210),    # Selected bkgrnd & txt for solving
            (250, 250, 250),
            (202, 202, 202),       # Filled arc
            (0,255,0),
            (255,255,0),
            (0,0,255),
            (255,0,0),
            ],
    },
    "Zarina" : {
        "fonts" : {
            "canvas" : {
                "faceName.text" : "D050000L",
                "faceName" : "Comfortaa",
                "size" : 26,
                "weight" : "bold",
            },
            "messages" : {
                "faceName" : "Helvetica",
                "size" : 12,
            },
        },
        "colours" : [
            (230, 230, 255),
            (81, 154, 186),
            (61,61,61),
            (230, 230, 255),
            (81, 154, 186),     # Frame border
            (230, 230, 255),
            (230, 230, 255),
            (220, 220, 245),
            (64, 64, 64),
            (248, 128, 112),
            (81, 154, 186),
            (238, 172, 178),    # Error bkgrnd & txt
            (138, 44, 53),
            (50, 50, 255),      # Selected bkgrnd & txt
            (255, 255, 255),
            (50, 50, 255),      # Selected bkgrnd & txt for creation
            (255, 255, 255),
            (103, 80, 164),       # Filled arc
            (0,255,0),
            (255,255,0),
            (0,0,255),
            (255,0,0),
            ],
    }
}

# 'weights" for fonts
#
class ownWeight(IntEnum):
    EXTRA_THIN = 50     # "extra thin"
    THIN = 100          # "thin"
    LIGHT = 200         # "light"
    NORMAL = 400        # "normal"
    MEDIUM = 500        # medium
    BOLD = 700          # "bold"
    EXTRA_BOLD = 800    # "extra bold"

# ownColour - General and portable colour definition
#
class ownColour:
    r:int
    g:int
    b:int
    a:int   # alpha
    l:int   # light percent

    def __init__(self, rgb:tuple[int,int,int] | None = None, alpha:int | None = None, light:int | None = None):
        if rgb is not None:
            self.r = rgb[0]
            self.g = rgb[1]
            self.b = rgb[2]
        else:
            self.r = 255
            self.g = 255
            self.b = 255

        self.a = alpha if alpha is not None else 255
        self.l = light if light is not None else 0
        self.other:Any = None

    def __repr__(self):
        return f"({self.r}, {self.g}, {self.b}) alpha = {self.a} - light = {self.l} - Other = {self.other}"

    def copy(self, other:ownColour):  # noqa: F821
        self.r = other.r
        self.g = other.g
        self.b = other.b
        self.a = other.a
        self.l = other.l

# ownFont - Information about a font
#
class ownFont:
    def __init__(self):
        self.faceName:str = DEFAULT_FONT_NAME
        self.size:int = DEFAULT_FONT_SIZE
        self.weight:ownWeight = ownWeight.NORMAL
        self.italic:bool = False

    def __repr__(self):
        return f"Font : {self.faceName} x {self.size} pt\n\tWeight : {self.weight} - italic : {'yes' if self.italic else 'no'}"

# Informations about a graphic theme
#
class ownTheme:
    def __init__(self, name:str | None = None):
        self.name_:str = "" if name is None else name
        self.canvasFont_:ownFont = ownFont()
        self.textFont_:ownFont = ownFont()
        self.colours_: list[ownColour] = []

    # Properties
    #

    # Name of current theme
    @property
    def name(self)->str:
        return self.name_
    @name.setter
    def name(self, name: str):
        self.name_ = name

    # Clear the list of colours
    def clear(self):
        self.colours_.clear()

    # Add an item
    def append(self, value:ownColour):
        self.colours_.append(value)

    #
    # Access to a colour by index (theme as a list)
    #

    def __getitem__(self, index:int)->ownColour:
        if index < 0 or index>=len(self.colours_):
            raise IndexError
        return self.colours_[index]

    def __setitem__(self, index:int, value: ownColour):
        size:int = len(self.colours_)
        if index < 0 or index>size:
            raise IndexError

        if index < size:
            self.colours_[index] = value    # Modify
        else:
            self.append(value)

    # len / size of internal colours list
    def __len__(self)->int:
        return len(self.colours_)
# EOF
