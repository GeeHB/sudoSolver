# coding=UTF-8
#
#   File        :   wxSolver.py
#
#   Author      :   GeeHB
#
#   Description :   draw sudoku using the wxPython library
#                   Fedora : sudo dnf install python3-wxpython4
#
import json
import pathlib
import sys
from enum import IntEnum
from typing import override

from GUIStrings import STR_ERROR_NO_WXPYTHON

try :
    import wx  # pyright: ignore[reportMissingTypeStubs]
    import wx.adv
    from wx.core import NullFont
    #from wx.core import GUIEventLoop
except ModuleNotFoundError:
    print(STR_ERROR_NO_WXPYTHON)
    sys.exit(0)

import GUIConsts
import GUIStrings
import GUITheme
import helpers
import menuConsts
import ownExceptions
import solver
from element import (
    element,
    hypColourID,
)
from options import (
    APP_SHORT_NAME,
    arrayComplexity,
    options,
    progressMode,
)
from pointer import (
    ARRAY_SIZE,
    LINE_COUNT,
    ROW_COUNT,
    VALUE_MAX,
    pointer,
)


# Edition modes
#
class wxEditionMode(IntEnum):
    MODE_NONE = 0
    MODE_CREATION = 1
    MODE_RESOLUTION = 2

# Actions on hyp. list
#
class wxHypAction(IntEnum):
    ACTION_LIST_SET = 1
    ACTION_LIST_CLEAR = 2
    ACTION_HYP_REJECT = 3
    ACTION_HYP_ACCEPT = 4

# wxMainFrame
#   abstract class
#
#   Allow interactions with contained toolbar/sidebar and canvas panel
#
class wxMainFrame(wx.Frame):

    # App. states
    #

    # Edition mode changed
    def modeChanged(self, mode:wxEditionMode):
        pass

    # Theme just changed
    def themeChanged(self):
        pass

    # count of elements changed
    def countChanged(self, newValue:int):
        pass

    # Hypothesis / tag management
    def hyp_action(self, todo:wxHypAction, colours: list[hypColourID] | None = None)->bool:
        return False

    def hyp_setList(self, colours: list[hypColourID]):
        self.hyp_action(wxHypAction.ACTION_LIST_SET, colours)

    def hyp_onClear(self):
        self.hyp_action(wxHypAction.ACTION_LIST_CLEAR)

    def hyp_onReject(self, colours: list[hypColourID]):
        self.hyp_action(wxHypAction.ACTION_HYP_REJECT, colours)

    def hyp_onValidate(self, colours: list[hypColourID]):
        self.hyp_action(wxHypAction.ACTION_HYP_ACCEPT, colours)

    # End of edition
    #
    def onStopEdition(self, canceled:bool = False):
        pass

# wxOwnPanel - abstract class base for all panel objects
#
class wxOwnPanel(wx.Panel):
    def __init__(self, parent: wxMainFrame):
        super().__init__(parent)
        self.parent_: wxMainFrame = parent

    def init_start(self):
        pass

    def init_done(self):
        pass

# wxTagsPanel - Show selected tags
#
class wxTagsPanel(wxOwnPanel):
    # Construction
    def __init__(self, parent: wxMainFrame):
        wxOwnPanel.__init__(self, parent)

        self.colours_ : list[GUITheme.ownColour] = []   # tags colours
        self.hyps_ : list[int] = [] # hyps. in use

    # GUI initialization
    @override
    def init_start(self):
        self.Bind(wx.EVT_PAINT, self._draw_onPaint)  # pyright: ignore[reportUnknownMemberType]
        self.Show()

    # Set theme's colours
    def setBackgroundColour(self, colour: GUITheme.ownColour):
        super().SetBackgroundColour(colour.other)

    def setHypothesisColours(self, colours: list[GUITheme.ownColour]):
        if len(colours) == 4:
            self.colours_.clear()
            for col in colours:
                self.colours_.append(col)
            self.Refresh()

    # New hyp.
    def hyp_add(self, colID:int, add:bool = True):
        if colID not in self.hyps_:
            if not add:
                self.hyp_pop()
            self.hyps_.append(colID)
            self.Refresh()

    # Remove an hyp. (the last one)
    def hyp_pop(self):
        if len(self.hyps_) > 0:
            self.hyps_.pop()
            self.Refresh()

    # Remove all hyp.
    def hyp_clear(self):
        self.hyps_.clear()
        self.Refresh()

    # Draw a coloured tag
    def drawTag(self, destDC:wx.DC, colour:GUITheme.ownColour, x:int, y:int, width:int, rightAlign:bool = False):
        destDC.SetBrush(wx.Brush(colour.other))
        destDC.SetPen(wx.TRANSPARENT_PEN)

        radius = int(width / 2)

        if width == GUIConsts.TAG_MIN_SIZE:
            destDC.DrawCircle(
                x - radius,
                y + radius,
                radius)
        else:
            points = [
                (0, 0),
                (0, width + radius),
                (radius, width),
                (width, width+radius),
                (width, 0)
            ]

            destDC.DrawPolygon(points, x - (width if rightAlign else 0), y)  # pyright: ignore[reportUnknownMemberType]

    # Draw the tags
    def _draw_onPaint(self, event : wx.Event):
        if len(self.hyps_) > 0 and len(self.colours_) == 4:
            x:int = GUIConsts.TAG_BORDER
            y:int = GUIConsts.TAG_PADDING
            w:int = int((GUIConsts.TAG_PANEL_HEIGHT - 2*GUIConsts.TAG_PADDING) * 2 / 3)
            vOffset:int = int(w / 2) + 3

            paintDC = wx.PaintDC(self)
            for colID in self.hyps_:
                self.drawTag(paintDC, self.colours_[colID-1], x, y, w, False)
                x+=vOffset

# wxOwnTimer - my own timer
#
class wxOwnTimer(wx.Timer):
    # Construction
    def __init__(self, owner:wx.EvtHandler, Id:int, freq:int, oneTime:bool = False):
        self.id_:int = Id + GUIConsts.TIMER_ID_FIRST
        self.freq_:int = freq
        self.onlyOnce_:bool = oneTime

        super().__init__(owner, self.id_)


    @property
    def id(self)->int:
        return self.id_

    def isSet(self)->bool:
        return self.IsRunning()

    def start(self, newFreq:int|None = None):
        if newFreq is not None :
            self.freq_ = newFreq    # Change frequency
        self.Start(self.freq_, oneShot=(wx.TIMER_ONE_SHOT if self.onlyOnce_ else wx.TIMER_CONTINUOUS))

    def stop(self):
        if self.IsRunning():
            self.Stop()

# wxSolverApp - Abstract class for application
#
class wxSolverApp(wx.App, solver.solverApp):
    # Constructor
    #
    def __init__(self, params: options):
        wx.Log.SetLogLevel(wx.LOG_Error)  # pyright: ignore[reportUnknownMemberType]
        wx.App.__init__(self)  # pyright: ignore[reportUnknownMemberType]
        solver.solverApp.__init__(self, params)

        self.mainFrame_ : wxSolverFrame = wxSolverFrame(params)

    # GUI initialization
    #
    @override
    def initialize(self):
        self.mainFrame_.initialize()

    # Start drawings / UI
    #
    @override
    def start(self):
        self.mainFrame_.Show()
        self.MainLoop()  # pyright: ignore[reportUnknownMemberType]

    # End drawings
    #
    @override
    def end(self):
        self.mainFrame_.end()

# wxSolverCanvas - Canvas using wxPython lib
#
class wxSolverCanvas(wxOwnPanel, solver.solver):
    #
    #  key codes
    #
    KEY_MOVE_LEFT:int = wx.WXK_LEFT
    KEY_MOVE_RIGHT:int = wx.WXK_RIGHT
    KEY_MOVE_UP:int = wx.WXK_UP
    KEY_MOVE_DOWN:int = wx.WXK_DOWN

    # Change element value
    KEY_REMOVE_VALUE:int = wx.WXK_DELETE
    KEY_REMOVE_VALUE_BIS:int = wx.WXK_BACK

    KEY_VALUE_DEC:int = wx.WXK_PAGEDOWN
    KEY_VALUE_DEC_PAD:int = wx.WXK_NUMPAD_PAGEDOWN
    KEY_VALUE_INC:int = wx.WXK_PAGEUP
    KEY_VALUE_INC_PAD:int = wx.WXK_NUMPAD_PAGEUP

    # Set value
    KEY_VALUE_1:int = 325 #ord('1')
    KEY_VALUE_9:int = 333 #ord('9')

    KEY_VALUE_KPAD_1:int = wx.WXK_NUMPAD1
    KEY_VALUE_KPAD_9:int = wx.WXK_NUMPAD1

    KEY_ENTER: int = wx.WXK_RETURN
    KEY_NUM_ENTER:int = wx.WXK_NUMPAD_ENTER

    EDIT_CANCEL:int = wx.WXK_ESCAPE

    # Constructor
    #
    def __init__(self, parent: wxMainFrame, hypsPanel: wxTagsPanel, params : options):
        wxOwnPanel.__init__(self, parent)
        solver.solver.__init__(self, params)
        self.hypsPanel_ = hypsPanel

        # Display
        self.memDC_: wx.MemoryDC | None = None # all display are made in a memory DC
        self.elementFont_: wx.Font
        self.directDraw_:bool = False
        self.clientSize_: wx.Size = wx.Size(0,0)
        self.textOffsets_:list[tuple[wx.Size,wx.Size]] = []  # for text in array (0 : element size, 1 : help size)

        # Helpers
        self.helpers_:helpers.helpers = helpers.helpers()

        # Timers (selection, completion and notification)
        self.timers_:list[wxOwnTimer] = []
        self.timers_.append(wxOwnTimer(self, GUIConsts.TIMER_ID_SELECTED, GUIConsts.TIMER_RATE_SELECTED))
        self.timers_.append(wxOwnTimer(self, GUIConsts.TIMER_ID_COMPLETED, GUIConsts.TIMER_RATE_COMPLETED, True))     # "one shot" timer
        self.timers_.append(wxOwnTimer(self, GUIConsts.TIMER_ID_NOTIFYING, GUIConsts.TIMER_RATE_NOTIFYING))

        self.notifyShow_:bool = False
        self.notifyCount_:int = 0

        self.menuThemesID_:dict[str,int] = {}

    # GUI initialization
    #
    @override
    def init_start(self):
        solver.solver.initialize(self)

        self._params_load() # reload parameters

        self._theme_changeByName(self.theme_.name, True)
        self._draw_fontSize2PixelSize()

        self._menu_create()

        # Associate event to handlers
        #
        self.Bind(wx.EVT_KEY_DOWN, self.OnKeyDown)  # pyright: ignore[reportUnknownMemberType]

        self.Bind(wx.EVT_LEFT_UP, self._mouse_onLButtonUp)  # pyright: ignore[reportUnknownMemberType]
        self.Bind(wx.EVT_LEFT_DCLICK, self._mouse_onLButtonDblClick)  # pyright: ignore[reportUnknownMemberType]
        self.Bind(wx.EVT_MIDDLE_DOWN, self._mouse_onMButtonDown)  # pyright: ignore[reportUnknownMemberType]
        self.Bind(wx.EVT_RIGHT_UP, self._mouse_onRButtonUp)  # pyright: ignore[reportUnknownMemberType]

        self.Bind(wx.EVT_MENU, self.menu_handleEvent)  # pyright: ignore[reportUnknownMemberType]
        self.Bind(wx.EVT_PAINT, self._draw_onPaint)  # pyright: ignore[reportUnknownMemberType]
        self.Bind(wx.EVT_SIZE, self._draw_onSize)  # pyright: ignore[reportUnknownMemberType]
        self.Bind(wx.EVT_TIMER, self._timer_handleEvent) # pyright: ignore[reportUnknownMemberType]

        self.SetFocus()
        self.Show()

    @override
    def init_done(self):
        # a temp file ?
        if self.sudoku_.file_tempExists():
            try:
                self.hypsColours_.fromTemp(self.sudoku_.file_tempLoad())    # always load temp file
                self.sudoku_.solution_exist() # ensure the soluce has been successfully reloaded

                # Hyps and associated colours
                cols:list[hypColourID] = self.hypsColours_.toList()
                for id in range(len(cols)-1) :
                    self.hypsPanel_.hyp_add(cols[id+1])
                self.parent_.hyp_setList(cols)

                self._edit_countChanged(False)
                self.draw_update()
            except ownExceptions.sudokuError as e:
                print(f"Error in the temp file - {e}")

            self.sudoku_.file_tempRemove()  # no need to keep it any longer

    # End drawings
    #
    @override
    def end(self):
        #if self.sudoku_.modified and not self.sudoku_.completed():
        if not self.sudoku_.completed:
            self.sudoku_.file_tempSave(self.hypsColours_.toTemp())     # keep a copy of current array as a temp file

        self._notify_stop(True)
        self._edit_stop(True)

        self._draw_freeMemoryDC()

        self._params_save()

    # Set/change the current array's filename
    #
    @override
    def setFilename(self, fileName:str | None, create:bool = False):
        if fileName is not None:
            solver.solver.setFilename(self, fileName, create)

            title : str = APP_SHORT_NAME
            if len(fileName) > 0:
                title = title + " - " + fileName

            self.parent_.SetTitle(title)

    #
    # Event handlers
    #


    # Keyboard events
    #
    def OnKeyDown(self, event :  wx.KeyEvent):
        if self.edition_.editing :
            self._edit_array(event)
            return

        event.Skip()  # Allow other handlers to process the key

    # User has just finished the sudoku
    #
    def _completed(self):
        self._resolve_showStats(True)
        self._edit_stop()

    #
    #  Drawings
    #

    # Draw background, frames and borders
    #
    @override
    def _draw_background(self):
        if self.memDC_ is not None and 0 != self.extSquareWidth_ :
            self.memDC_.Clear()

            # Sudoku
            #

            # thin borders ...
            pen = wx.Pen(self.theme_[GUITheme.colourID.ID_FRAME_BORDER].other, 1, wx.PENSTYLE_SOLID)
            self.memDC_.SetPen(pen)

            for line in range(LINE_COUNT):
                for row in range(ROW_COUNT):
                    x = row * self.extSquareWidth_ + self.offsets_[0]
                    y = line * self.extSquareWidth_ + self.offsets_[1]
                    self.memDC_.DrawLine(x, y, x, y + self.extSquareWidth_)
                    self.memDC_.DrawLine(x, y + self.extSquareWidth_, x + self.extSquareWidth_, y + self.extSquareWidth_)

            if self.helpers_.showMatrix:
                x = self.helpers_.offsets_[0]
                y = self.helpers_.offsets_[1]

                elementWidth = self.helpers_.squareWidth_ + 2 * GUIConsts.EXT_BORDER_THICK
                matrixWidth:int = 3 * elementWidth
                offset:int = 0
                for _ in range(4):
                    self.memDC_.DrawLine(x + offset, y, x + offset, y + matrixWidth) # Vert.
                    self.memDC_.DrawLine(x, y + offset, x + matrixWidth, y + offset) # Horz.
                    offset+=elementWidth

                self._draw_helpMatrix()

            # ... large ext. borders
            penLarge = wx.Pen(self.theme_[GUITheme.colourID.ID_FRAME_BORDER].other, GUIConsts.EXT_BORDER_THICK, wx.PENSTYLE_SOLID)
            self.memDC_.SetPen(penLarge)
            lSquare = self.extSquareWidth_ * 3

            for line in range(3):
                for row in range(3):
                    x = row * lSquare + self.offsets_[0]
                    y = line * lSquare + self.offsets_[1]
                    self.memDC_.DrawLine(x, y,x, y + lSquare)
                    self.memDC_.DrawLine(x, y + lSquare,x + lSquare, y + lSquare)
                    self.memDC_.DrawLine(x + lSquare, y + lSquare,x + lSquare, y)
                    self.memDC_.DrawLine(x + lSquare, y, x, y)

    @override
    def _draw_end(self):
        if not self.directDraw_:
            self.Refresh()
        else:
            if self.memDC_ is not None and self.memDC_.IsOk():
                bmpSize : wx.Size = self.memDC_.GetSize()
                clientDC = wx.ClientDC(self)
                clientDC.Blit(0, 0, bmpSize.width, bmpSize.height, self.memDC_, 0, 0)    # blit memory bitmap onto dc

    # Delete current memory DC
    def _draw_freeMemoryDC(self):
        if self.memDC_ :
            self.memDC_.SelectObject(wx.NullBitmap) # Free previous bitmap if any
            self.memDC_ = None

    # Draw the proposed values matrix and values
    #
    def _draw_helpMatrix(self):
        if self.helpers_.showMatrix and self.memDC_ is not None and self.sudoku_.isOk():
            values : list[int] = self.sudoku_.getAllowedValues(self.edition_.currentPos_) if self.edition_.editing and self.sudoku_[self.edition_.currentPos_.index].isChangeable() else []
            value:int = 0

            self.memDC_.SetFont(self.helpFont_) # use small font

            x:int = 0
            y:int = self.helpers_.offsets_[1] + GUIConsts.EXT_BORDER_THICK
            w:int = (self.helpers_.squareWidth_ + 2 * GUIConsts.EXT_BORDER_THICK)
            for _ in range(3):
                x = self.helpers_.offsets_[0] + GUIConsts.EXT_BORDER_THICK
                for _ in range(3):
                    value+=1
                    self._draw_singleValue(self.memDC_,
                        value if value in values else 0,
                        x, y,
                        self.helpers_.squareWidth_,
                        GUITheme.colourID.ID_FRAME_BK_EVEN,
                        GUITheme.colourID.ID_DEFAULT_TXT,
                        1)
                    x+=w
                y+=w

            # Draw values
            #
            if self.helpers_.displayCompleted : # and not self.edition_.creating:
                radius:int = w // 2 - GUIConsts.EXT_BORDER_THICK
                x-=2*w + GUIConsts.EXT_BORDER_THICK
                y+=GUIConsts.VALUES_SPACE
                start:float = 0.0
                end:float = 90.0

                for id, count in enumerate(self.sudoku_.numbers_):
                    self.memDC_.SetPen(wx.Pen(self.theme_[GUITheme.colourID.ID_CANVAS_BK].other, 1 , wx.PENSTYLE_SOLID))
                    self.memDC_.SetBrush(wx.Brush(self.theme_[GUITheme.colourID.ID_CANVAS_BK].other))
                    self.memDC_.DrawRectangle(wx.Point(x, y), wx.Size(2 * radius + 1, 2 * radius + 1))  # Erase first

                    if count > 0:
                        self.memDC_.SetPen(wx.Pen(self.theme_[GUITheme.colourID.ID_FRAME_BORDER].other, 1 , wx.PENSTYLE_SOLID))
                        self.memDC_.SetBrush(wx.Brush(self.theme_[GUITheme.colourID.ID_PROGRESS_ARC_BK].other))

                        start = end - 40 * count
                        if start < 0.0 : start += 360.0
                        self.memDC_.DrawEllipticArc(x, y, 2 * radius, 2 * radius, start, end)   # Progress arc

                        self.memDC_.SetPen(wx.Pen(self.theme_[GUITheme.colourID.ID_ORIGINAL_TXT].other, 1 , wx.PENSTYLE_SOLID))
                        self.memDC_.SetBrush(wx.TRANSPARENT_BRUSH)
                        self.memDC_.DrawCircle(x + radius, y + radius, radius)  # Full circle border

                        self.memDC_.SetTextForeground(self.theme_[GUITheme.colourID.ID_ORIGINAL_TXT if count == VALUE_MAX else GUITheme.colourID.ID_PROGRESS_ARC_TXT].other)
                        self.memDC_.DrawText(str(id + 1), x + self.textOffsets_[id][1].x, y + 1 + self.textOffsets_[id][1].y)

                    y+=(w + GUIConsts.VALUES_BORDER)

            self.memDC_.SetFont(self.elementFont_)

    def _draw_helpMatrix_ex(self):
        if self.helpers_.showMatrix:
            self._draw_startUp()
            self._draw_helpMatrix()
            self._draw_end()

    # The window's size has changed
    #
    @override
    def _draw_newClientSize(self, newWidth:int, newHeight:int, boxWidth:int | None = None):
        if self.helpers_.showMatrix:
            boxWidth = (newWidth - 2 * GUIConsts.DELTA_W - GUIConsts.HELP_SPACE) // (ROW_COUNT + 2)
            solver.solver._draw_newClientSize(self, newWidth, newHeight, boxWidth)
            self.helpers_.squareWidth_ = self.intSquareWidth_ // GUIConsts.HELP_RATIO

            # Update vertical offset
            if self.params_.center :
                self.offsets_ = (GUIConsts.DELTA_W + (self.width_ - GUIConsts.HELP_SPACE - self.extSquareWidth_ * (2 + ROW_COUNT)) // 2,
                    self.offsets_[1])

            # Help matrix position
            self.helpers_.offsets_ = (self.offsets_[0] + ROW_COUNT * self.extSquareWidth_ + GUIConsts.HELP_SPACE, self.offsets_[1] + GUIConsts.HELP_SPACE)
        else:
            solver.solver._draw_newClientSize(self, newWidth, newHeight)

    # Draw the canvas and its content
    #
    def _draw_onPaint(self, event : wx.Event):
        if self.memDC_ is not None and self.memDC_.IsOk():
            bmpSize : wx.Size = self.memDC_.GetSize()
            paintDC = wx.PaintDC(self)
            paintDC.Blit(0, 0, bmpSize.width, bmpSize.height, self.memDC_, 0, 0)    # blit memory bitmap onto dc

    # Window's size just changed
    #
    def _draw_onSize(self, event : wx.SizeEvent):
        self.clientSize_ = self.GetClientSize() # Size minus menu height
        self._draw_newClientSize(self.clientSize_.width, self.clientSize_.height)

        self._draw_freeMemoryDC()

        # Create memory DC with bitmap
        self._draw_startUp()

        self._theme_fontChanged()       # update with newly computed font size

        # Redraw the whole array
        self._draw_background()
        self.draw()

    # Redraw selected element
    #
    def _draw_selectionBlink(self):
        self._draw_startUp()
        self._draw_selectedElement(self.edition_.changeSelectedStatus())
        self._draw_end()

    # Draw/erase a single element and its background
    #
    @override
    def _draw_singleElement(self, row:int, line:int, value:int | None, bkColourID:int, txtColourID:int, hypColID:int):
        # too small to be drawn ?
        if self.memDC_ is None or 0 == self.extSquareWidth_ :
            return

        # top-left corner position
        x = row * self.extSquareWidth_ + GUIConsts.EXT_BORDER_THICK + self.offsets_[0]
        y = line * self.extSquareWidth_ + GUIConsts.EXT_BORDER_THICK + self.offsets_[1]

        self._draw_singleValue(self.memDC_, value, x, y, self.intSquareWidth_, bkColourID, txtColourID, 0)

        # Hypothesis/Tag ?
        if hypColID != hypColourID.NO_HYP:
            self.hypsPanel_.drawTag(self.memDC_,
                self.theme_[hypColID + GUITheme.colourID.ID_TAG_1 - 1],
                x + self.intSquareWidth_ - GUIConsts.TAG_PADDING,
                y + GUIConsts.TAG_PADDING,
                self.tagWidth_,
                True
            )

    # Draw/erase a single value (element or proposed value) and its background
    #
    def _draw_singleValue(self, memDC:wx.DC, value:int | None, x:int, y:int, squareWidth:int,bkColourID:int, txtColourID:int, ratioId:int = 0):
        # Erase background
        memDC.SetBrush(wx.Brush(self.theme_[bkColourID].other))
        memDC.SetPen(wx.TRANSPARENT_PEN)
        memDC.DrawRectangle(x, y, squareWidth + 1, squareWidth + 1)

        # The value (if valid)
        #
        #   the 'valid' font is already selected onto the DC !!!
        #
        if value is not None and value > 0:
            memDC.SetTextForeground(self.theme_[txtColourID].other)
            try:
                memDC.DrawText(str(value), x + self.textOffsets_[value-1][ratioId].x, y + self.textOffsets_[value-1][ratioId].y)
            except IndexError:
                print(f"IndexError - value = {value} - ratioId = {ratioId}")

    @override
    def _draw_startUp(self):
        if self.memDC_ is None :
            bmp = wx.Bitmap()
            bmp.CreateWithDIPSize(self.clientSize_, self.GetDPIScaleFactor())
            self.memDC_ = wx.MemoryDC(bmp)

            self._theme_fontChanged()    # Apply theme
            self.memDC_.SetBackground(wx.Brush(self.theme_[GUITheme.colourID.ID_CANVAS_BK].other))
            self.memDC_.Clear()

    # Edition of current array
    #
    def _edit_array(self, event: wx.KeyEvent):
        keyCode = event.GetKeyCode()
        self.edition_.validate()
        match keyCode:
            # position
            case self.KEY_MOVE_LEFT:
                self.edition_.currentPos_.decRow()
            case self.KEY_MOVE_RIGHT:
                self.edition_.currentPos_.incRow()
            case self.KEY_MOVE_UP:
                self.edition_.currentPos_.decLine()
            case self.KEY_MOVE_DOWN:
                self.edition_.currentPos_.incLine()

            # set/modify value
            case self.KEY_VALUE_DEC | self.KEY_VALUE_DEC_PAD:
                if self._edit_decValue() : self._edit_countChanged()
            case self.KEY_VALUE_INC | self.KEY_VALUE_INC_PAD:
                if self._edit_incValue() : self._edit_countChanged()
            case self.KEY_REMOVE_VALUE:
                if self._edit_removeValue() : self._edit_countChanged()

            case key if key in range(self.KEY_VALUE_1, self.KEY_VALUE_9 + 1):
                if -1 != self._edit_setValue(key - self.KEY_VALUE_1 + 1)  :
                    self._edit_countChanged()

            # end / cancel edition
            case self.KEY_ENTER | self.KEY_NUM_ENTER:
                self._edit_done()
                return
            case self.EDIT_CANCEL:
                self._edit_cancel()
                return

            case _:
                pass

        self._edit_updatePos(self.edition_.currentPos_, self.edition_.prevPos_)

    # Cancel
    #
    @override
    def _edit_cancel(self)->bool:
        done:bool = False
        modified:bool = self.sudoku_.modified

        if not modified or (modified and wx.MessageBox(GUIStrings.STR_CANCEL_LOOSE_CHANGES, GUIStrings.STR_CREATE_CANCEL,
                    wx.ICON_QUESTION | wx.YES_NO, self) == wx.YES):
            if super()._edit_cancel():
                self.edition_.modified = False # !!!
                self.draw()
                done = True

            if self.sudoku_.edit_rejectAll() > 0 :
                self._edit_countChanged() # should be enough

            self.parent_.hyp_onClear()
            self._edit_stop()
            self.draw_update()

        return done

    # Count of non empty elements has changed
    #
    def _edit_countChanged(self, checkCount:bool = False):
        if checkCount:
            self.sudoku_.nonEmptyItems()
        self.parent_.countChanged(self.sudoku_.nonEmpty)

        if self.sudoku_.completed:
            self._timer_start(GUIConsts.TIMER_ID_COMPLETED)

    # Start edition or resolution
    #
    def _edit_createOrResolve(self, create:bool, row:int | None = None, line:int | None = None):
        if self.sudoku_.completed:
            return  # nothing to do if already finished

        if create:
            self.edition_.creating = True
            self.parent_.modeChanged(wxEditionMode.MODE_CREATION)
        else:
            if not self.sudoku_.isEmpty():
                self.edition_.manualSolving = True
                self.parent_.modeChanged(wxEditionMode.MODE_RESOLUTION)
            else:
                return  # User can't edit empty sudokus

        if row is not None and line is not None:    # selected item has just been clicked (or not)
            self.edition_.currentPos_.moveTo(line,row)
            self.edition_.prevPos_ = None

        self._edit_start(create, row is None)

    # The suser select or unselect a display helper
    #
    def _edit_displayHelperChanged(self):
        if not self.edition_.editing:
            return

        if self.helpers_.showColAndLine:
            self._timer_stop(GUIConsts.TIMER_ID_SELECTED)
        else:
            self._timer_start(GUIConsts.TIMER_ID_SELECTED)

        self.draw(redrawBackground=True,idSelected=self.edition_.currentPos_.index)

    # Done / End
    #
    def _edit_done(self):
        if self.edition_.creating:
            self.parent_.hyp_onClear()
            self.sudoku_.edit_acceptAll(True)
            self.sudoku_.solution_remove()      # No 'old' solution

        self._edit_stop()
        self._hyp_updateNonEmptyCount()

        #self.draw_update()


    # Start edition mode
    #
    @override
    def _edit_start(self, creationMode: bool, initPos:bool = True):
        self._notify_stop() # Don't forget to stop prev. notification timer !

        if creationMode:
            self.parent_.hyp_onClear()
            if self.sudoku_.modified:
                if wx.MessageBox(GUIStrings.STR_MODIFIED_ARRAY, GUIStrings.STR_CREATE,
                        wx.ICON_QUESTION | wx.YES_NO, self) == wx.NO:
                    self.parent_.modeChanged(wxEditionMode.MODE_NONE)
                    self.edition_.editing = False
                    return

                if self.sudoku_.setOriginal():
                    self.draw_update()
        else:
            if not self.sudoku_.found :
                self.parent_.modeChanged(wxEditionMode.MODE_NONE)
                self.edition_.editing = False
                self._resolve_searchSolution()
                return

        super()._edit_start(creationMode, initPos)

        self._menu_setItemsStates()

        # Anything to edit ?
        if len(self.sudoku_) == 0:
            self.sudoku_.empty()    # Create an array with empty elements

        if initPos:
            self.edition_.clear()    # move cursor to (0,0)
        else:
            self.edition_.selected = False

        if self.helpers_.redrawAll:
            self.draw() # First time display without blinking !!!

        if not self.helpers_.showColAndLine:
            self._timer_start(GUIConsts.TIMER_ID_SELECTED)

        if len(self.hypsColours_)>1:
            self.parent_.hyp_action(wxHypAction.ACTION_LIST_SET, self.hypsColours_.toList())

        self._draw_selectionBlink()
        self._draw_helpMatrix_ex()


    # End of edition mode
    #
    @override
    def _edit_stop(self, endApp:bool = False):
        super()._edit_stop(endApp)

        if not endApp:
            self._menu_setItemsStates()
            self._notify_stop()
            self._timer_stop()      # Stop all timers

            if self.helpers_.redrawAll:
                self.draw() # redraw the whole matrix
                self._draw_helpMatrix_ex()
            else:
                self._draw_startUp()
                self._draw_selectedElement(False)
                self._draw_helpMatrix()
                self._draw_end()

            self.parent_.modeChanged(wxEditionMode.MODE_NONE)

    # Undo
    #
    def _edit_undo(self)->int:
        id:int = super()._edit_undo()
        if id > -1:
            self.draw()
        return id

    # Update array during edition
    #
    @override
    def _edit_updatePos(self, currentPos:pointer, prevPos:pointer | None = None):
        if self.helpers_.redrawAll:
            if self._timer_isSet(GUIConsts.TIMER_ID_SELECTED):
                self._timer_reset(GUIConsts.TIMER_ID_SELECTED)
                self.edition_.selected = False
            self.draw() # redraw the whole matrix

        super()._edit_updatePos(currentPos, prevPos)

        self._draw_helpMatrix_ex()

    #
    # Files / arrays
    #

    # Quit
    #
    def _file_exit(self):
        if self.edition_.modified and wx.NO == wx.MessageBox(
                    GUIStrings.STR_NOT_SAVED, GUIStrings.STR_EXIT,
                    wx.ICON_QUESTION | wx.YES_NO, self):
            return

        self.Close(True)

    # Create a new or empty array
    #
    def _file_new(self, menuId:int):
        if not self.edition_.editing:   # accelerators still active even when associated menu items are disabled !
            if (self.edition_.modified
                and not self.sudoku_.completed
                and wx.MessageBox(GUIStrings.STR_NOT_SAVED, GUIStrings.STR_NEW,
                        wx.ICON_QUESTION | wx.YES_NO, self) == wx.NO
            ):
                    return

            match menuId:
                case menuConsts.ID_CREATE_EASY:
                    self.sudoku_.new(arrayComplexity.Easy)
                case menuConsts.ID_CREATE_MEDIUM:
                    self.sudoku_.new(arrayComplexity.Medium)
                case menuConsts.ID_CREATE_HARD:
                    self.sudoku_.new(arrayComplexity.Hard)
                case _:
                    self.sudoku_.new(arrayComplexity.Empty)

            self._menu_setItemsStates()

            self.parent_.hyp_onClear()
            self._edit_countChanged(True) # new elements have values
            self.draw_update()

    # Load an array
    #
    def _file_open(self):
        if (not self.sudoku_.completed
            and self.edition_.modified
            and wx.MessageBox(GUIStrings.STR_NOT_SAVED, GUIStrings.STR_LOAD,
                    wx.ICON_QUESTION | wx.YES_NO, self) == wx.NO
        ):
                return

        with wx.FileDialog(self, GUIStrings.STR_LOAD, wildcard=GUIStrings.STR_WILDCARD,
                            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fileDialog:  # pyright: ignore[reportUnknownArgumentType, reportUnknownVariableType, reportUnknownMemberType]

            if fileDialog.ShowModal() == wx.ID_CANCEL:  # pyright: ignore[reportUnknownMemberType]
                return     # the user changed his mind

        # New file just loaded
        if self.fromFile(fileDialog.GetPath()) :  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType]
            self._menu_setItemsStates()

            self.parent_.hyp_onClear()
            self._edit_countChanged() # new elements have values

    # Save current array
    #
    def _file_save(self):
        if self.sudoku_.isEmpty():
            wx.MessageBox(GUIStrings.STR_EMPTY_ARRAY, GUIStrings.STR_SAVE,
                        wx.ICON_EXCLAMATION | wx.OK, self)
            return

        if self.sudoku_.completed:
            wx.MessageBox(GUIStrings.STR_FINISHED_ARRAY, GUIStrings.STR_SAVE,
                        wx.ICON_EXCLAMATION | wx.OK, self)
            return

        path:str | None = self.filename
        done:bool = False
        wildcard = GUIStrings.STR_WILDCARD

        with wx.FileDialog(
            self,
            message=GUIStrings.STR_SAVE,
            defaultFile=path,
            wildcard=wildcard,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
        ) as dlg:  # pyright: ignore[reportUnknownVariableType]
            if dlg.ShowModal() == wx.ID_OK:  # pyright: ignore[reportUnknownMemberType]
                path = dlg.GetPath()  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]

                # Save the sudoku
                path = self.sudoku_.file_save(newFileName=path, addExtent = GUIStrings.FILE_EXTENSION)  # pyright: ignore[reportUnknownArgumentType]
                done = path is not None and len(path)>0  # pyright: ignore[reportArgumentType]

        if done :
            self.edition_.modified = False
            self.setFilename(path)
            self._menu_setItemsStates()

            wx.MessageBox(f"{GUIStrings.STR_SAVE_SUCCESS} '{self.filename}'",
                        GUIStrings.STR_SAVE, wx.ICON_INFORMATION | wx.OK, self)

    #
    # Help / offered values
    #

    # User select an hyp. colour in the combo
    def help_onComboSelect(self, event: wx.CommandEvent):
        match event.GetString():
            case GUIStrings.STR_HELP_OFFER:
                self._help_offerValue()

            case GUIStrings.STR_HELP_ERROR:
                self._help_randomError()

            case GUIStrings.STR_HELP_ERRORS:
                self._help_showErrorCount()

            case GUIStrings.STR_HELP_OBVIOUS_SINGLE:
                self._obvious_findSingleValue(True)

            case GUIStrings.STR_HELP_OBVIOUS_ALL:
                self._obvious_findValues(True)

            case _:
                pass    # ???

        self.SetFocusIgnoringChildren()     # canvas keep keyboard focus

    # Show a single randomly choosen offered value
    def _help_offerValue(self):
        pos:int = self.sudoku_.help_offerValue()
        if -1 == pos :
            wx.MessageBox(GUIStrings.STR_HELP_ARRAY_FULL, GUIStrings.STR_HELP_OFFER,
                        wx.ICON_EXCLAMATION | wx.OK, self)
        else:
            self._notify_start()
            self.edition_.moveTo(pos)
            self._edit_countChanged()

            if self.helpers_.redrawAll:
                self._edit_updatePos(pointer(pos), self.edition_.currentPos_)
            else:
                self.draw_update()

    # Show a single randomly choosen error (if any)
    def _help_randomError(self):
        pos:int = self.sudoku_.help_singleError()
        if -1 == pos :
            wx.MessageBox(GUIStrings.STR_HELP_NO_ERROR, GUIStrings.STR_HELP_ERROR,
                        wx.ICON_EXCLAMATION | wx.OK, self)
        else:
            self.sudoku_[pos].error = True
            self.draw_update()
            self._notify_start()

    # Show count of errors
    def _help_showErrorCount(self):
        count:int = self.sudoku_.help_errorCount()
        wx.MessageBox(
            GUIStrings.STR_HELP_NO_ERROR if 0 == count else f"{count} {GUIStrings.STR_HELP_FOUND_ERRORS}",
            GUIStrings.STR_HELP_ERRORS,
            wx.ICON_EXCLAMATION | wx.OK, self
        )

    #
    # Hypothesis and tags
    #

    def _hyp_init(self):
        self.hypsColours_.clear()
        self.parent_.hyp_action(wxHypAction.ACTION_LIST_CLEAR)
        self.parent_.modeChanged(wxEditionMode.MODE_NONE)

    # The user click on a colour in the combo
    #
    #  colID : index (in the theme list) of the selected colour
    #
    #  @return : new hyps list if colour is valid None otherwise
    #
    def hyp_onComboSelect(self, colID:int)->list[hypColourID] | None:
        if colID > hypColourID.NO_HYP and -1 == self.hypsColours_.getIndex(colID):
            added:bool = self.hypsColours_.append(hypColourID(colID))
            self.hypsPanel_.hyp_add(colID, added)

            curElmnt:element = self.sudoku_[self.edition_.currentPos_.index]
            if (not curElmnt.isEmpty()
                and not curElmnt.isOriginal()
                and wx.MessageBox(GUIStrings.STR_HYP_CURRENT_POS, GUIStrings.STR_HYP_SET,
                        wx.ICON_QUESTION | wx.YES_NO, self) == wx.YES):
                curElmnt.hypothesis = colID   # Current element is set to the new hyp.

            self.SetFocusIgnoringChildren()     # canvas keep keyboard focus
            return self.hypsColours_.toList()

        return None

    # Reject current hyp. => all values tagged will loose their tag
    #
    #   @return : count of rejeccted elements or 0 on error
    #
    def _hyp_reject(self)->int:
        count:int = 0
        id:int = len(self.hypsColours_)
        if id > 1:
            col, position = self.hypsColours_[id - 1]
            if position is not None:
                prev:int | None = self.sudoku_[position].num
                count = self.sudoku_.hyp_reject(col)
                self.hypsColours_.pop()

                self.edition_.moveTo(position)
                self._draw_selectionBlink()

                if prev is not None:        # ???
                    wx.MessageBox(f"{GUIStrings.STR_HYP_REJECTED_VALUE}{prev}", GUIStrings.STR_HYP_REJECT, wx.ICON_INFORMATION, self)

                self.parent_.hyp_onReject(self.hypsColours_.toList())

                if self.helpers_.showColAndLine:
                    self._edit_updatePos(self.edition_.currentPos_)
                else:
                    self.draw_update()
        return count

    # Update setted elements count
    def _hyp_updateNonEmptyCount(self):
        self.sudoku_.nonEmptyItems()
        self._edit_countChanged()

    # Accept the current hyp. => all tagged values will get prev. hyp. tag if exists or no tag (final validation)
    #
    #   @return : Count of validated elements or 0 on error
    #
    def _hyp_validate(self)->int:
        id:int = len(self.hypsColours_)
        count:int=0
        if id > 1:
            count = self.sudoku_.hyp_accept(self.hypsColours_.getColIDAt(id-1), self.hypsColours_.getColIDAt(id-2))
            self.hypsColours_.pop() # current colour merged with prev.
            self.parent_.hyp_onValidate(self.hypsColours_.toList())
            self._edit_updatePos(self.edition_.currentPos_, self.edition_.prevPos_)

            if not self.helpers_.redrawAll:
                self.draw_update()
        return count

    #
    #  Menus
    #

    # Create the menubar and accelerators
    #
    def _menu_create(self):
        # Files
        fileMenu = wx.Menu()

        fileMenu.Append(wx.ID_OPEN)
        fileMenu.Append(wx.ID_SAVE)

        fileMenu.AppendSeparator()
        fileMenu.Append(wx.ID_EXIT, "E&xit\tAlt-X", "Close window and exit program.")

        # Display
        displayMenu = wx.Menu()

        displayMenu.AppendCheckItem(menuConsts.ID_DISPLAY_CENTER, menuConsts.IDS_DISPLAY_CENTER)
        displayMenu.Check(menuConsts.ID_DISPLAY_CENTER, self.params_.center)
        displayMenu.AppendSeparator()

        displayMenu.AppendCheckItem(menuConsts.ID_DISPLAY_HELP_MATRIX, menuConsts.IDS_DISPLAY_HELP_MATRIX)
        displayMenu.Check(menuConsts.ID_DISPLAY_HELP_MATRIX, self.helpers_.showMatrix)

        displayMenu.AppendCheckItem(menuConsts.ID_DISPLAY_HELP_NUMBERS_COUNT, menuConsts.IDS_DISPLAY_HELP_NUMBERS_COUNT)
        displayMenu.Check(menuConsts.ID_DISPLAY_HELP_NUMBERS_COUNT, self.helpers_.showMatrix and self.helpers_.displayCompleted)
        displayMenu.AppendSeparator()

        displayMenu.AppendCheckItem(menuConsts.ID_DISPLAY_HELP_COL_LINE, menuConsts.IDS_DISPLAY_HELP_COL_LINE)
        displayMenu.Check(menuConsts.ID_DISPLAY_HELP_COL_LINE, self.helpers_.showColAndLine)

        displayMenu.AppendCheckItem(menuConsts.ID_DISPLAY_HELP_NUMBER, menuConsts.IDS_DISPLAY_HELP_NUMBER)
        displayMenu.Check(menuConsts.ID_DISPLAY_HELP_NUMBER, self.helpers_.highLightValue)

        #displayMenu.AppendCheckItem(menuConsts.ID_DISPLAY_HELP_COMPLETE, menuConsts.IDS_DISPLAY_HELP_COMPLETE)
        #displayMenu.Check(menuConsts.ID_DISPLAY_HELP_COMPLETE, self.helpers_.autoComplete)

        # Themes management
        displayMenu.AppendSeparator()
        themesMenu = wx.Menu()
        for name in list(GUITheme.colourThemes.keys()):
            newID:int = int(wx.NewIdRef().GetId())  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType]
            self.menuThemesID_[name] = newID
            #themesMenu.AppendCheckItem(newID, name)
            #themesMenu.Check(newID, self.theme_.name == name)
            themesMenu.Append(newID, name)

        displayMenu.Append(wx.ID_ANY, menuConsts.IDS_DISPLAY_THEMES, themesMenu)

        # Creation
        createMenu = wx.Menu()
        createMenu.Append(menuConsts.ID_CREATE_EMPTY, menuConsts.IDS_CREATE_EMPTY)
        createMenu.Append(menuConsts.ID_CREATE_EASY, menuConsts.IDS_CREATE_EASY)
        createMenu.Append(menuConsts.ID_CREATE_MEDIUM, menuConsts.IDS_CREATE_MEDIUM)
        createMenu.Append(menuConsts.ID_CREATE_HARD, menuConsts.IDS_CREATE_HARD)
        createMenu.AppendSeparator()
        createMenu.Append(menuConsts.ID_EDIT_UNDO, menuConsts.IDS_CREATE_UNDO)
        createMenu.AppendSeparator()
        createMenu.Append(menuConsts.ID_EDIT_MODIFY, menuConsts.IDS_CREATE_MODIFY)
        createMenu.Append(menuConsts.ID_EDIT_DONE, menuConsts.IDS_CREATE_DONE)
        createMenu.Append(menuConsts.ID_EDIT_CANCEL, menuConsts.IDS_CREATE_CANCEL)

        # Resolution
        solveMenu = wx.Menu()
        solveMenu.Append(menuConsts.ID_SOLVE_MANUAL, menuConsts.IDS_SOLVE_MANUAL)
        solveMenu.Append(menuConsts.ID_SOLVE_OBVIOUS, menuConsts.IDS_SOLVE_OBVIOUS)

        resolveMenu = wx.Menu()
        resolveMenu.Append(menuConsts.ID_SOLVE_RESOLVE_SINGLE, menuConsts.IDS_SOLVE_RESOLVE_SINGLE)
        resolveMenu.Append(menuConsts.ID_SOLVE_RESOLVE_MULTI, menuConsts.IDS_SOLVE_RESOLVE_MULTI)
        solveMenu.Append(menuConsts.ID_SOLVE, menuConsts.IDS_SOLVE_RESOLVE, resolveMenu)

        solveMenu.Append(menuConsts.ID_SOLVE_REVERT, menuConsts.IDS_SOLVE_REVERT)

        # Menu bar creation
        self.menuBar_ : wx.MenuBar = wx.MenuBar()
        self.parent_.SetMenuBar(self.menuBar_)
        self.menuBar_.Append(fileMenu, menuConsts.IDS_FILE)
        self.menuBar_.Append(displayMenu, menuConsts.IDS_DISPLAY)
        self.menuBar_.Append(createMenu,menuConsts.IDS_CREATE)
        self.menuBar_.Append(solveMenu, menuConsts.IDS_SOLVE)

        self.parent_.SetMenuBar(self.menuBar_)
        self._menu_setItemsStates()     # initial states for items

        # Accelerators
        #
        entries:list[wx.AcceleratorEntry] = []

        # Show help
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('H'), menuConsts.ID_DISPLAY_HELP_MATRIX))

        # 'Create' menu
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('0'), menuConsts.ID_CREATE_EMPTY))
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, wx.WXK_NUMPAD0, menuConsts.ID_CREATE_EMPTY))
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('1'), menuConsts.ID_CREATE_EASY))
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, wx.WXK_NUMPAD1, menuConsts.ID_CREATE_EASY))
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('2'), menuConsts.ID_CREATE_MEDIUM))
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, wx.WXK_NUMPAD2, menuConsts.ID_CREATE_MEDIUM))
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('3'), menuConsts.ID_CREATE_HARD))
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, wx.WXK_NUMPAD3, menuConsts.ID_CREATE_HARD))

        # Edit
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('Z'), menuConsts.ID_EDIT_UNDO))
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('M'), menuConsts.ID_EDIT_MODIFY))

        # Solve
        entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('R'), menuConsts.ID_SOLVE_REVERT))

        accel = wx.AcceleratorTable(entries)
        self.SetAcceleratorTable(accel)

    # Check/handle menu event from contextual menu
    #
    #   menuId : Menu item id
    #
    #   @return : True if item has been handled
    #
    def _menu_handleContextualItems(self, menuId:int)->bool:
        done:bool = False

        # Check values
        for index in range(VALUE_MAX):
            if menuConsts.ID_POPUP_VALUES[index] == menuId:
                self._edit_setValue(index+1)
                done = True
                break

        # Empty ?
        if menuConsts.ID_POPUP_VALUES[VALUE_MAX] == menuId:
                self._edit_removeValue()
                done = True

        if done:
            self._edit_countChanged()

        return done

    # Click on a menu item
    #
    def menu_handleEvent(self, event:wx.MenuEvent):
        menuId = event.GetId()

        # From the contextual menu ?
        if self._menu_handleContextualItems(menuId):
            self._edit_updatePos(self.edition_.currentPos_, self.edition_.prevPos_)
            return

        # Other menu items
        match menuId:
            case menuConsts.ID_CREATE_EMPTY | menuConsts.ID_CREATE_EASY | menuConsts.ID_CREATE_MEDIUM | menuConsts.ID_CREATE_HARD :
                if not self.edition_.editing:
                    self._hyp_init()
                    self._file_new(menuId)
            case wx.ID_OPEN:
                self._hyp_init()
                self._file_open()
            case wx.ID_SAVE:
                self._hyp_init()
                self._file_save()

            case menuConsts.ID_DISPLAY_CENTER:
                actual:bool = self.params_.center
                self.params_.center = not actual

                self._draw_newClientSize(self.width_, self.height_)     # compute new dims
                self.draw_update()

            case menuConsts.ID_DISPLAY_HELP_MATRIX:
                self.helpers_.showMatrix = not self.helpers_.showMatrix
                self._draw_newClientSize(self.width_, self.height_)     # compute new dims
                self._theme_fontChanged()
                self.draw_update()

                self.menuBar_.Enable(menuConsts.ID_DISPLAY_HELP_NUMBERS_COUNT, self.helpers_.showMatrix)

            case menuConsts.ID_DISPLAY_HELP_NUMBERS_COUNT:
                self.helpers_.displayCompleted = not self.helpers_.displayCompleted
                self.draw_update()

            case menuConsts.ID_DISPLAY_HELP_COL_LINE:
                self.helpers_.showColAndLine = not self.helpers_.showColAndLine
                self._edit_displayHelperChanged()

            case menuConsts.ID_DISPLAY_HELP_NUMBER:
                self.helpers_.highLightValue = not self.helpers_.highLightValue
                self._edit_displayHelperChanged()

            case menuConsts.ID_EDIT_UNDO:
                self._edit_undo()
            case menuConsts.ID_EDIT_MODIFY:
                self._edit_createOrResolve(create = True)
            case menuConsts.ID_EDIT_DONE:
                self._edit_done()
            case menuConsts.ID_EDIT_CANCEL:
                self._edit_cancel()

            case menuConsts.ID_SOLVE_MANUAL:
                self._edit_createOrResolve(create = False)
            case menuConsts.ID_SOLVE_OBVIOUS:
                self._obvious_findValues(True)
            case menuConsts.ID_SOLVE_RESOLVE_SINGLE:
                    self._resolve_singleThreaded()
            case menuConsts.ID_SOLVE_RESOLVE_MULTI:
                    self._resolve_multiThreaded()
            case menuConsts.ID_SOLVE_REVERT:
                    self._menu_revertArray()

            case menuConsts.ID_HYP_VALIDATE:
                if self._hyp_validate():
                    self._hyp_updateNonEmptyCount()
            case menuConsts.ID_HYP_REJECT:
                if self._hyp_reject():
                    self._hyp_updateNonEmptyCount()

            case wx.ID_EXIT:
                self._file_exit()
            case _:
                pass

        # Change theme ?
        if menuId in self.menuThemesID_.values():
           keys:list[str] = [k for k, v in self.menuThemesID_.items() if v == menuId]
           self._theme_changeByName(keys[0])

    # Return to original array's state (remove added values)
    #
    def _menu_revertArray(self):
        if self.sudoku_.isOk():
            self.sudoku_.revert()
            self.draw_update()

    # Change items ' states
    #
    def _menu_setItemsStates(self):
        valid : bool = self.sudoku_.isOk()
        editOn : bool = self.edition_.editing
        solving : bool = self.edition_.manualSolving

        self.menuBar_.Enable(menuConsts.ID_EDIT_UNDO, editOn)
        self.menuBar_.Enable(menuConsts.ID_EDIT_DONE, editOn)
        self.menuBar_.Enable(menuConsts.ID_EDIT_CANCEL, editOn)

        #state : bool = not editOn
        state : bool = True
        self.menuBar_.Enable(menuConsts.ID_DISPLAY_HELP_MATRIX, state)
        self.menuBar_.Enable(menuConsts.ID_DISPLAY_HELP_NUMBERS_COUNT, state)
        self.menuBar_.Enable(menuConsts.ID_DISPLAY_HELP_COL_LINE, state)
        self.menuBar_.Enable(menuConsts.ID_DISPLAY_HELP_NUMBER, state)

        state = not (editOn or solving)
        self.menuBar_.Enable(menuConsts.ID_CREATE_EMPTY, state)
        self.menuBar_.Enable(menuConsts.ID_CREATE_EASY, state)
        self.menuBar_.Enable(menuConsts.ID_CREATE_MEDIUM, state)
        self.menuBar_.Enable(menuConsts.ID_CREATE_HARD, state)
        self.menuBar_.Enable(wx.ID_OPEN, state)
        self.menuBar_.Enable(wx.ID_SAVE, state)

        state = state and valid
        self.menuBar_.Enable(menuConsts.ID_EDIT_MODIFY, state)
        self.menuBar_.Enable(menuConsts.ID_SOLVE_MANUAL, state)

        self.menuBar_.Enable(menuConsts.ID_SOLVE, state)
        self.menuBar_.Enable(menuConsts.ID_SOLVE_OBVIOUS, solving)
        self.menuBar_.Enable(menuConsts.ID_SOLVE_REVERT, state)

    #
    # Mouse management and event handling
    #

    # User clicked  with left button
    #
    def _mouse_onLButtonUp(self, event:wx.MouseEvent):
        if self.edition_.editing :
            newPos: tuple[int,int,int] = self._mouse_translatePosition(pos=(event.x, event.y))
            match newPos[0]:
                case solver.ownZone.ZONE_ARRAY:
                    self.edition_.validate()
                    if  self.edition_.currentPos_.moveTo(pos=(newPos[1], newPos[2])):   # click on the array
                        self._edit_updatePos(self.edition_.currentPos_, self.edition_.prevPos_)

                case solver.ownZone.ZONE_HELP_MATRIX:
                    value:int = 1 + 3 * newPos[2] + newPos[1]   # Value in the help matrix
                    if -1 == self._edit_setValue(value)  :
                        self._edit_setValue(0)  # click on empty proposal
                    self._edit_countChanged()

                    if self.helpers_.redrawAll :
                        self.draw()
                    else:
                        self._draw_helpMatrix_ex()
                        self._draw_selectedElement()    # update selected item (don't wait for 'blink')

                case _:
                    event.Skip()  # Allow other handlers to process the event

    # Double click with left button -> start edition or resolution
    #
    def _mouse_onLButtonDblClick(self, event:wx.MouseEvent):
        if (self.sudoku_.isOk()
            and not self.sudoku_.completed
            and not self.edition_.editing
        ):
            clickPos : tuple[int, int, int] = self._mouse_translatePosition(pos=(event.x, event.y))
            if clickPos[0] == solver.ownZone.ZONE_ARRAY:

                if self.sudoku_.isEmpty():
                    self._edit_createOrResolve(create = True, row = clickPos[1], line = clickPos[2])
                else:
                    dlg = wx.MessageDialog(
                        self,
                        GUIStrings.STR_EDIT_OR_SOLVE,
                        GUIStrings.STR_MODIFICATION,
                        wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION
                    )

                    dlg.SetYesNoLabels(menuConsts.IDS_SOLVE_RESOLVE, GUIStrings.STR_EDIT)  # pyright: ignore[reportUnknownMemberType]
                    result = dlg.ShowModal()

                    match result:
                        case wx.ID_YES:
                            self._edit_createOrResolve(create = False, row = clickPos[1], line = clickPos[2])
                        case wx.ID_NO:
                            self._edit_createOrResolve(create = True, row = clickPos[1], line = clickPos[2])
                        case _:
                            pass

                    dlg.Destroy()

    # User press middle button
    #
    def _mouse_onMButtonDown(self, event:wx.MouseEvent):
    #def _mouse_onRButtonUp(self, event:wx.MouseEvent):
        if self.sudoku_.isOk():
            print(self.sudoku_.toStr(True))
            #print(self.sudoku_.numbers_)
        else:
            print("Empty array")
        """
        newPos: tuple[int, int,int] = self._mouse_translatePosition(pos=(event.x, event.y))
        print(f"Position : {newPos}")
        if newPos[0] == solver.ownZone.ZONE_ARRAY :
            position:pointer = pointer()
            position.moveTo(pos=(newPos[1], newPos[2]))
            print(self.sudoku_[position.index])
        """

        event.Skip()  # Allow other handlers to process the key

    # User pressed the right button => display contextual menu
    #
    #def _mouse_onMButtonDown(self, event:wx.MouseEvent):
    def _mouse_onRButtonUp(self, event:wx.MouseEvent):
        if self.edition_.editing and self.helpers_.showMatrix:
            self.edition_.validate()
            clickPos:tuple[int, int, int] = self._mouse_translatePosition(pos=(event.x, event.y))
            if clickPos[0] == solver.ownZone.ZONE_ARRAY and self.edition_.currentPos_.moveTo(pos=(clickPos[1], clickPos[2])):
                self._edit_updatePos(self.edition_.currentPos_, self.edition_.prevPos_)

            if self.sudoku_[self.edition_.currentPos_.index].isChangeable():
                # possible values
                values:list[int] =self.sudoku_.getAllowedValues(self.edition_.currentPos_)

                # Generate a contextual menu at mouse pos with all possible values
                popUp: wx.Menu = wx.Menu()
                popUp.Append(menuConsts.ID_POPUP_VALUES[9], menuConsts.IDS_POPUP_EMPTY)
                popUp.Enable(menuConsts.ID_POPUP_VALUES[9], not self.sudoku_[self.edition_.currentPos_.index_].isEmpty())
                for index in range(1,10):
                    id = menuConsts.ID_POPUP_VALUES[index-1]
                    popUp.Append(id, f"{index}")
                    popUp.Enable(id, index in values)

                self.PopupMenu(popUp, event.GetPosition())
                popUp.Destroy()

                return

        event.Skip()  # Allow other handlers to process the event

    # Mouse position : client -> array coordinates
    #
    # pos : Mouse coordinates
    #
    # @return : (ZoneID, x coordinate, y coordinate)
    #           If ZoneID == ZONE_NOWHERE, x and y are undefined
    @override
    def _mouse_translatePosition(self, pos: tuple[int,int])->tuple[solver.ownZone, int, int]:
        ret:tuple[int, int, int] = solver.solver._mouse_translatePosition(self, pos)
        if ret[0] == solver.ownZone.ZONE_NOWHERE and self.helpers_.showMatrix:
            # not in the array -> in the matrix ?
            elementWidth = self.helpers_.squareWidth_ + 2 * GUIConsts.EXT_BORDER_THICK
            matrixWidth:int = 3 * elementWidth

            if (pos[0] >= self.helpers_.offsets_[0]
                and pos[1] >= self.helpers_.offsets_[1]
                and pos[0] < (self.helpers_.offsets_[0] + matrixWidth)
                and pos[1] < (self.helpers_.offsets_[1] + matrixWidth)
            ):
                return (solver.ownZone.ZONE_HELP_MATRIX, (pos[0] - self.helpers_.offsets_[0]) // elementWidth,
                    (pos[1] - self.helpers_.offsets_[1]) // elementWidth)

        return ret

    #
    #  Element(s)' notifications
    #

    # redraw all elements in a notification state
    #
    def _notify_drawElements(self):
        super()._notify_drawElements()

        self._draw_startUp()
        position:pointer = pointer(game = False)
        for line in range(LINE_COUNT):
            for row in range(ROW_COUNT):
                currentElement = self.sudoku_[position.index]
                if currentElement.notifying and self.edition_.currentPos_ != position: # don't redraw selected element
                    bk, txt = self._theme_getElementColours(position.index, False)
                    self._draw_singleElement(
                        row, line,
                        currentElement.num if self.notifyShow_ else 0,
                        bk, txt,
                        currentElement.hypothesis,
                    )

                position+=1 # next element ...
        self._draw_end()
        self.notifyShow_ = not self.notifyShow_

        self.notifyCount_-=1
        if 1 == self.notifyCount_:
            self._notify_stop()

    @override
    def _notify_start(self):
        self._timer_stop(GUIConsts.TIMER_ID_NOTIFYING)

        super()._notify_start()
        self.notifyShow_ = False    # Start with drawing the item
        max:int = GUIConsts.BLINK_COUNT_NOTIFYING
        self.notifyCount_ = max if (max % 2) == 0 else max - 1
        self._timer_start(GUIConsts.TIMER_ID_NOTIFYING)

    @override
    def _notify_stop(self, endApp:bool = False):
        if self._timer_isSet(GUIConsts.TIMER_ID_NOTIFYING):
            self._timer_stop(GUIConsts.TIMER_ID_NOTIFYING)
            super()._notify_stop(endApp)

            if self.sudoku_.notify_end() and not endApp:
                self.draw() # redraw the whole matrix
                self._draw_helpMatrix_ex()

    #
    # Parameters
    #

    # Get the parameters file name
    def _params_getFilename(self)->str:
        baseDir = pathlib.Path(__file__).resolve().parent
        fullPath = baseDir / GUIStrings.FILE_PARAMS_NAME
        return str(fullPath)

    # Loading parameters
    #
    def _params_load(self):
        filePath:pathlib.Path = pathlib.Path(self._params_getFilename())
        if filePath.exists() :
            with open(filePath, "r", encoding="utf-8") as f:
                parameters = json.load(f)

            self.theme_.name = parameters.get(GUIStrings.STR_PARAMS_THEME, GUITheme.DEF_THEME_NAME)

            if GUIStrings.STR_PARAMS_CENTER in parameters :
                self.params_.center = self._params_str2bool(parameters[GUIStrings.STR_PARAMS_CENTER])

            if GUIStrings.STR_PARAMS_SHOW_MATRIX in parameters :
                self.helpers_.showMatrix = self._params_str2bool(parameters[GUIStrings.STR_PARAMS_SHOW_MATRIX])

            if GUIStrings.STR_PARAMS_COMPLETED in parameters :
                self.helpers_.displayCompleted = self._params_str2bool(parameters[GUIStrings.STR_PARAMS_COMPLETED]) and self.helpers_.showMatrix

            if GUIStrings.STR_PARAMS_COL_LINE in parameters :
                self.helpers_.showColAndLine = self._params_str2bool(parameters[GUIStrings.STR_PARAMS_COL_LINE])

            if GUIStrings.STR_PARAMS_HILITE_VALUE in parameters :
                self.helpers_.highLightValue = self._params_str2bool(parameters[GUIStrings.STR_PARAMS_HILITE_VALUE])

    # Saving parameters
    #
    def _params_save(self):
        parameters:dict[str, str | int] = {}

        parameters[GUIStrings.STR_PARAMS_THEME] = self.theme_.name
        parameters[GUIStrings.STR_PARAMS_CENTER] = GUIStrings.STR_YES if self.params_.center else GUIStrings.STR_NO
        parameters[GUIStrings.STR_PARAMS_SHOW_MATRIX] = GUIStrings.STR_YES if self.helpers_.showMatrix else GUIStrings.STR_NO
        parameters[GUIStrings.STR_PARAMS_COMPLETED] = GUIStrings.STR_YES if self.helpers_.displayCompleted else GUIStrings.STR_NO
        parameters[GUIStrings.STR_PARAMS_COL_LINE] = GUIStrings.STR_YES if self.helpers_.showColAndLine else GUIStrings.STR_NO
        parameters[GUIStrings.STR_PARAMS_HILITE_VALUE] = GUIStrings.STR_YES if self.helpers_.highLightValue else GUIStrings.STR_NO

        with open(self._params_getFilename(), "w", encoding="utf-8") as f:
            json.dump(parameters, f, indent=4)

    # Conversion for parameters file
    #
    # value : string to convert
    #
    # @return : True if value is "Yes"
    #
    def _params_str2bool(self, value:str)->bool:
        return (value == GUIStrings.STR_YES)

    #
    # Obvious values
    #

    # Find all the obvious values
    #
    #
    #   showDlg : if True, message boxes are displayed
    #
    #   @return : count of values found
    #
    def _obvious_findValues(self, showDlg:bool)->int:
        count = 0
        if self.sudoku_.isOk():
            if self.obvious_findValues():
                self._edit_countChanged() # new elements have values
                self.draw_update()
                self._notify_start()
                count = self.stats_.obvValues_
                if showDlg:
                    wx.MessageBox(f"Found {self.stats_.obvValues_} obvious values in {round(self.stats_.obvDuration_,2)} sec.",
                        APP_SHORT_NAME, wx.ICON_INFORMATION | wx.OK, self)
            else:
                if showDlg:
                    wx.MessageBox(GUIStrings.STR_HELP_NO_OBVIOUS, APP_SHORT_NAME, wx.ICON_INFORMATION | wx.OK, self)
        return count

    # Find an obvious value
    #
    #   showDlg : if True, a message box is displayed on error
    #
    #   @return : True if a value has been found
    #
    def _obvious_findSingleValue(self, showDlg:bool)->bool:
        if self.sudoku_.isOk() :
            id = self.sudoku_.obvious_findSingleValue()
            if id != -1 :
                self.sudoku_[id].hypothesis = self.hypsColours_.getTopColourID()
                self.edition_.moveTo(id)
                self._edit_countChanged()
                self.draw_update()
                self._notify_start()
                return True
            else:
                if showDlg:
                    wx.MessageBox(GUIStrings.STR_HELP_NO_OBVIOUS, APP_SHORT_NAME, wx.ICON_INFORMATION | wx.OK, self)
        return False

    #
    # Resolving
    #

    def _resolve_multiThreaded(self):
        if self.sudoku_.isOk():
            self.directDraw_ = True
            self.params_.progressMode_ = progressMode.PROGRESS_MULTITHREADED

            if not self.resolve():
                wx.MessageBox(GUIStrings.STR_NO_SOLUTION, APP_SHORT_NAME, wx.ICON_INFORMATION | wx.OK, self)
                return

            self.parent_.countChanged(self.sudoku_.nonEmpty)
            self.directDraw_ = False
            self.draw_update()
            self._resolve_showStats()

    def _resolve_singleThreaded(self):
        if self.sudoku_.isOk():
            self.params_.progressMode_ = progressMode.PROGRESS_SHOW_SAME_THREAD

            if self.resolve():
                self.parent_.countChanged(self.sudoku_.nonEmpty)
                self.draw_update()
                self._resolve_showStats(False)
            else:
                wx.MessageBox(GUIStrings.STR_NO_SOLUTION, APP_SHORT_NAME, wx.ICON_INFORMATION | wx.OK, self)

    # Search a solution for the current array
    #
    def _resolve_searchDone(self):
        self._menu_revertArray()
        if not self.sudoku_.found:
            wx.MessageBox(GUIStrings.STR_SOLVE_NO_SOLUCE, GUIStrings.STR_SOLUTION, wx.ICON_INFORMATION | wx.OK, self)
        else:
            self.edition_.manualSolving = True
            self.parent_.modeChanged(wxEditionMode.MODE_RESOLUTION)
            self._edit_start(False, False)

    def _resolve_searchSolution(self):
        dlg = wx.Dialog(self,
                        title=GUIStrings.STR_SOLVE_SEARCH,
                        size=wx.Size(250, 100),
                        style=wx.DEFAULT_DIALOG_STYLE & ~(wx.RESIZE_BORDER | wx.MINIMIZE_BOX))
        wx.StaticText(dlg, label=GUIStrings.STR_SOLVE_SEARCHING, pos=wx.Point(150, 100))
        dlg.CentreOnParent()
        dlg.Show()

        # Where stuff is done !!!
        import threading
        def run():
            self.params_.progressMode_ = progressMode.PROGRESS_NONE
            self.resolve()
            wx.CallAfter(dlg.Destroy)   # close dialog when finished
            wx.CallAfter(self._resolve_searchDone)

        t = threading.Thread(target=run, daemon=True)
        t.start()

    # Show resolution stats
    #
    #   byUser : If True indicatres that soltion was found by the user
    #
    @override
    def _resolve_showStats(self, byUser:bool = True):
        if not byUser:
            wx.MessageBox(
                f"{GUIStrings.STR_FOUND_A_SOLUTION}:\n\t in {round(self.stats_.bruteDuration_,2)} sec.\n\t with {self.stats_.bruteAttempts_} attempt(s)",
                GUIStrings.STR_CONGRATULATIONS, wx.ICON_INFORMATION | wx.OK, self)
        else:
            wx.MessageBox(GUIStrings.STR_FOUND_SOLUTION,
                GUIStrings.STR_CONGRATULATIONS, wx.ICON_INFORMATION | wx.OK, self)

    #
    # Themes
    #

    # Add colour(s) to the internal list
    #
    #   @return : count of added colours
    #
    @override
    def _theme_addOwnColours(self)->int:
        col1:GUITheme.ownColour = GUITheme.ownColour(rgb=None)
        col1.copy(self.theme_.colours_[GUITheme.colourID.ID_SEL_CREATE_BK])  # Hightlight line & col during creation
        col1.l = GUITheme.COLOUR_LIGHTENING_STRONG
        self.theme_.colours_.append(col1)

        col2:GUITheme.ownColour = GUITheme.ownColour(rgb=None)
        col2.copy(self.theme_.colours_[GUITheme.colourID.ID_SEL_SOLVE_BK])   # Highlight line & col during resolution
        col2.l = GUITheme.COLOUR_LIGHTENING_STRONG
        self.theme_.colours_.append(col2)

        col3:GUITheme.ownColour = GUITheme.ownColour(rgb=None)
        col3.copy(self.theme_.colours_[GUITheme.colourID.ID_SEL_CREATE_BK])   # Show same value when creating array
        col3.l = GUITheme.COLOUR_LIGHTENING_SLIGHT
        self.theme_.colours_.append(col3)

        col4:GUITheme.ownColour = GUITheme.ownColour(rgb=None)
        col4.copy(self.theme_.colours_[GUITheme.colourID.ID_SEL_SOLVE_BK])   # Show same value when resolving
        col4.l = GUITheme.COLOUR_LIGHTENING_SLIGHT
        self.theme_.colours_.append(col4)

        col5:GUITheme.ownColour = GUITheme.ownColour(rgb=None)
        col5.copy(self.theme_.colours_[GUITheme.colourID.ID_ORIGINAL_TXT])   # Number when not completed
        col5.l = GUITheme.COLOUR_LIGHTENING_SOFT
        self.theme_.colours_.append(col5)

        return  (len(self.theme_.colours_) - GUITheme.colourID.ID_COLOUR_COUNT)

    # Change colours' theme
    #
    #   name : name of the new theme
    #   force : if True the new theme will be installed even if it's already in place
    #
    #   @return : True if installed
    #
    @override
    def _theme_changeByName(self, name:str, force:bool = False)->bool:
        ret:bool = solver.solver._theme_changeByName(self, name, force)
        if ret:
            # Apply new colours to hyp. panel
            self.hypsPanel_.setBackgroundColour(self.theme_.colours_[GUITheme.colourID.ID_CANVAS_BK])
            colours: list[GUITheme.ownColour] = [self.theme_.colours_[GUITheme.colourID.ID_TAG_1],
                    self.theme_.colours_[GUITheme.colourID.ID_TAG_2],
                    self.theme_.colours_[GUITheme.colourID.ID_TAG_3],
                    self.theme_.colours_[GUITheme.colourID.ID_TAG_4]
                    ]
            self.hypsPanel_.setHypothesisColours(colours)

            self._draw_freeMemoryDC()
            self._theme_fontChanged()
            self.draw(redrawBackground=True)
            self.parent_.themeChanged()
        return ret

    # Convert colour objects from ownColour to wx.Colour
    #
    @override
    def _theme_convertColours(self):
        for id in range(len(self.theme_)):
            basicColour:GUITheme.ownColour =self.theme_[id]
            self.theme_[id].other = wx.Colour(
                basicColour.r,
                basicColour.g,
                basicColour.b,
                basicColour.a)

            if basicColour.l != 0:  # Change ligthness ?
                self.theme_[id].other = self.theme_[id].other.ChangeLightness(100 + basicColour.l)

    # Set a new font (new name or new size)
    #
    def _theme_fontChanged(self):
        if self.memDC_ is not None and self.memDC_.IsOk():
            self._draw_fontSize2PixelSize()

            # small font size
            self.helpers_.fontSize_ = self.canvasFontSize_ // GUIConsts.HELP_RATIO

            self.memDC_.SetFont(NullFont)
            self.elementFont_ = wx.Font(pointSize=self.canvasFontSize_,
                            family=wx.FONTFAMILY_DEFAULT,
                            style=wx.FONTSTYLE_ITALIC if self.theme_.canvasFont_.italic else wx.FONTSTYLE_NORMAL,
                            weight=self.theme_.canvasFont_.weight,
                            faceName = self.theme_.canvasFont_.faceName)
            self.memDC_.SetFont(self.elementFont_)

            # create a smaller font for element's value help
            self.helpFont_ = wx.Font(pointSize=self.helpers_.fontSize_,
                            family=wx.FONTFAMILY_DEFAULT,
                            style=wx.FONTSTYLE_ITALIC if self.theme_.canvasFont_.italic else wx.FONTSTYLE_NORMAL,
                            weight=self.theme_.canvasFont_.weight,
                            faceName = self.theme_.canvasFont_.faceName)

            dims:wx.Size
            self.textOffsets_.clear()       # (re)compute offsets to center texts in array and help matrix
            for index in range(VALUE_MAX):
                dims = self.memDC_.GetTextExtent(f"{index+1}")
                realOffset = wx.Size((self.intSquareWidth_ - dims.width) // 2, (self.intSquareWidth_ - dims.height) // 2)
                smallOffset = wx.Size(realOffset.x // GUIConsts.HELP_RATIO, realOffset.y // GUIConsts.HELP_RATIO)
                self.textOffsets_.append((realOffset, smallOffset))

    # Get elements text and bk colours for edition or creation
    #
    #  @pos : Element's position
    #  @selected : Is the element selected ?
    #
    #  @return : Tuple(bk Colour, txt Colour)
    #
    @override
    def _theme_getElementColours(self, pos:int, selected:bool = False)->tuple[int,int]:
        colours:tuple[int,int] = super()._theme_getElementColours(pos, selected)    # get default colours

        if self.edition_.editing and pos != self.edition_.currentPos_.index:
            # Show line & col.
            if self.helpers_.showColAndLine:
                position:pointer = pointer(pos)
                if position.row == self.edition_.currentPos_.row or position.line == self.edition_.currentPos_.line:
                    colours = (GUITheme.colourID.ID_SEL_COL_LINE_CREATE_BK if self.edition_.creating else GUITheme.colourID.ID_SEL_COL_LINE_SOLVE_BK, colours[1])    # Same txt colour and use 'light' selected background

            # Show same number
            value:int | None = self.sudoku_[pos].num
            sel:int | None = self.sudoku_[self.edition_.currentPos_.index].num
            if self.helpers_.highLightValue and sel is not None and sel > 0 and sel == value:
                colours = (GUITheme.colourID.ID_SAME_VALUE_CREATE_BK if self.edition_.creating else GUITheme.colourID.ID_SAME_VALUE_SOLVE_BK, colours[1])

        return colours

    #
    # Timers
    #

    # Timer notification - called by sys.
    #
    def _timer_handleEvent(self, event : wx.Event):
        match (event.Id - GUIConsts.TIMER_ID_FIRST):
            case GUIConsts.TIMER_ID_SELECTED:
                self._draw_selectionBlink()

            case GUIConsts.TIMER_ID_COMPLETED:
                self._completed()

            case GUIConsts.TIMER_ID_NOTIFYING:
                self._notify_drawElements()

            case _ :
                event.Skip()

    # Is a timer set (started) ?
    #
    #   id : id of timer to check
    #
    #   @return : True if timer is started, False in all other cases
    #
    def _timer_isSet(self, id:int)->bool:
        return self.timers_[id].isSet()

    # Stop and restart a timer
    #
    #   id : id of the timer
    #
    def _timer_reset(self, id:int):
        self._timer_stop(id)
        self._timer_start(id)

    # start given timer
    def _timer_start(self, id:int):
        self.timers_[id].start()

    # Stop one or all timers
    #
    #   id : id of timer to be stopped. If None, all timers will be stopped
    #
    def _timer_stop(self, id:int|None = None):
        if id is not None:
            self.timers_[id].stop()
        else:
            for timer in range(GUIConsts.TIMER_COUNT):
                self._timer_stop(timer)
#
#  Owner-drawn combobox
#

# Own datas stored with combo's items
#
class wxOwnComboData:
    def __init__(self, id:int, colour:GUITheme.ownColour):
        self.id_:int = id   # Id of the hyp. colour
        self.colour_:wx.Colour = colour.other

# Owner-drawn combobox for hypothesis management
#
class wxOwnCombo(wx.adv.OwnerDrawnComboBox):
    # Construction
    def __init__(self, parent:wx.ToolBar, canvas: wxSolverCanvas):
        super().__init__(parent, id=wx.ID_ANY, pos=wx.DefaultPosition,
            size=wx.Size(GUIConsts.TAG_COMBO_WIDTH, -1),style=wx.CB_READONLY )

        self.canvas_:wxSolverCanvas = canvas
        self.hyps_:list[wxOwnComboData] = []    # no colours at startup !

    # Set or change colour list
    def setColours(self):
        self.Clear()
        self.hyps_.clear()

        data = wxOwnComboData(id=0, colour=GUITheme.ownColour())   # No hyp / No Colour
        self.hyps_.append(data)
        self.Append(f"{data.id_}", data)  # pyright: ignore[reportUnknownMemberType]

        for index in range(4):
            data = wxOwnComboData(index+1, self.canvas_.theme_[index + GUITheme.colourID.ID_TAG_1])

            self.hyps_.append(data)
            self.Append(f"{data.id_}", data)  # pyright: ignore[reportUnknownMemberType]

        self.SetSelection(0)  # pyright: ignore[reportCallIssue]

    # Update the combo to reflect user's hyp.
    def updateColours(self, colours: list[hypColourID])->int:
        self.setColours()

        count:int = len(colours)
        if count <= 1:  # should never be equal to 0 !!!!
            return self.GetSelection()  # pyright: ignore[reportReturnType]

        index:int = 0
        position:int
        while index < self.GetCount():
            data:wxOwnComboData = self.GetClientData(index)  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]

            try:
                position = colours.index(data.id_)  # pyright: ignore[reportArgumentType, reportUnknownMemberType]
            except ValueError:
                position = -1
                index+=1

            if position != -1 :
                if position != (count-1):
                    self.Delete(index)
                else:
                    self.SetSelection(index)  # pyright: ignore[reportCallIssue]
                    index+=1

        return self.GetSelection()  # pyright: ignore[reportReturnType]

    # Draw a single element in the drop list
    def OnDrawItem(self, dc: wx.DC, rect: wx.Rect, item:int, flags:int):
        if item == wx.NOT_FOUND:
            return

        data:wxOwnComboData = self.GetClientData(item)  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
        if data is not None and isinstance(data, wxOwnComboData):
            r = rect
            boxSize = r.height - 2 * GUIConsts.TAG_COMBO_BORDER
            col:wx.Colour = data.colour_

            if data.id_ != 0:
                # Draw a small colored rectangle
                dc.SetBrush(wx.Brush(colour=col))
                dc.SetPen(wx.Pen(col, 1))
                dc.DrawRectangle(r.x + GUIConsts.TAG_COMBO_BORDER
                    , r.y + GUIConsts.TAG_COMBO_BORDER,
                    r.width - 2 * GUIConsts.TAG_COMBO_BORDER,
                    boxSize
                )
            else:
                # if not a color draw text ...
                dc.SetFont(self.GetFont())
                textPosX = r.x + boxSize + GUIConsts.TAG_COMBO_BORDER
                if flags & wx.adv.ODCB_PAINTING_CONTROL:
                    dc.SetTextForeground(self.GetForegroundColour())
                elif flags & wx.adv.ODCB_PAINTING_SELECTED:
                    dc.SetTextForeground(wx.WHITE)
                else:
                    dc.SetTextForeground(col)
                dc.DrawLabel(GUIStrings.STR_HYP_NONE,
                                wx.Rect(textPosX, r.y, r.width - textPosX, r.height),
                                wx.ALIGN_LEFT | wx.ALIGN_CENTER_VERTICAL)

    def OnDrawBackground(self, dc:wx.DC, rect:wx.Rect, item:int, flags:int):
        if flags & wx.adv.ODCB_PAINTING_SELECTED and not (flags & wx.adv.ODCB_PAINTING_CONTROL):
            dc.SetBrush(wx.Brush(wx.Colour(GUIConsts.TAG_COMBO_SEL_COLOUR)))
            dc.SetPen(wx.TRANSPARENT_PEN)
            dc.DrawRectangle(rect)
        else:
            super().OnDrawBackground(dc, rect, item, flags)

    # Item's height
    def OnMeasureItem(self, item:int):
        return GUIConsts.TAG_COMBO_HEIGHT

    # Item's width
    def OnMeasureItemWidth(self, item:int):
        return -1  # use default width

# wxSolverFrame - App. main frame
#
class wxSolverFrame(wxMainFrame):
    def __init__(self, params: options):
        wx.Frame.__init__(self, None, title = APP_SHORT_NAME, style = wx.DEFAULT_FRAME_STYLE, size=wx.Size(450, 300))

        # Hypothesis and tag panel
        self.hypsPanel_ = wxTagsPanel(self)
        self.hypsPanel_.SetMinSize(wx.Size(-1, GUIConsts.TAG_PANEL_HEIGHT))

        # sudoku solver panel
        self.canvas_ = wxSolverCanvas(self, self.hypsPanel_, params)

        self._toolBar_Create()

        # Add the 2 panels to the frame's sizer
        mainSizer = wx.BoxSizer(wx.VERTICAL)
        mainSizer.Add(self.hypsPanel_, 0, wx.EXPAND)    # pyright: ignore[reportUnknownMemberType]
        mainSizer.Add(self.canvas_, 1, wx.EXPAND)       # pyright: ignore[reportUnknownMemberType]
        self.SetSizer(mainSizer)

        # Bind events to handlers
        self.Bind(wx.EVT_MENU, self.menu_handleEvent)  # pyright: ignore[reportUnknownMemberType]
        self.Bind(wx.EVT_COMBOBOX, self._hyp_onComboSelect, self.hypsCombo_)  # pyright: ignore[reportUnknownMemberType]
        self.Bind(wx.EVT_COMBOBOX, self._help_onComboSelect, self.helpCombo_)  # pyright: ignore[reportUnknownMemberType]

    # GUI initialization
    #
    def initialize(self):
        self.hypsPanel_.init_start()
        self.canvas_.init_start()

        # updates ...
        self.hypsCombo_.setColours()
        self.themeChanged()
        self.countChanged(self.canvas_.sudoku_.nonEmpty)
        self.modeChanged(wxEditionMode.MODE_NONE)

        # Let's go !!!
        self.Centre()
        self.Show()

        self.hypsPanel_.init_done()
        self.canvas_.init_done()

    # Create the toolbar
    #
    def _toolBar_Create(self):
        self.toolBar_:wx.ToolBar = self.CreateToolBar(wx.TB_HORIZONTAL | wx.TB_FLAT | wx.TB_TEXT)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
        self.toolBar_.SetToolBitmapSize(wx.Size(16, 16))  # default bitmaps size

        self.labelMode_ = wx.StaticText(self.toolBar_, label=GUIStrings.STR_TOOLBAR)
        self.toolBar_.AddControl(self.labelMode_)
        self.labelCount_ = wx.StaticText(self.toolBar_, label=GUIStrings.STR_FILLED)
        self.toolBar_.AddControl(self.labelCount_)
        self.toolBar_.AddSeparator()

        # Hypothesis and tags
        self.hypsCombo_ = wxOwnCombo(self.toolBar_, self.canvas_)
        self.toolBar_.AddControl(self.hypsCombo_, menuConsts.IDS_TIP_HYP_COMBO)

        self.toolBar_.AddTool(menuConsts.ID_HYP_VALIDATE                        # pyright: ignore[reportCallIssue, reportUnknownMemberType]
                    , menuConsts.IDS_HYP_VALIDATE
                    , wx.ArtProvider.GetBitmap(wx.ART_ADD_BOOKMARK, wx.ART_TOOLBAR)         # pyright: ignore[reportUnknownMemberType, reportArgumentType]
                    , menuConsts.IDS_TIP_HYP_VALIDATE
                   )
        self.toolBar_.AddTool(menuConsts.ID_HYP_REJECT                          # pyright: ignore[reportCallIssue, reportUnknownMemberType]
                    , menuConsts.IDS_HYP_REJECT
                    , wx.ArtProvider.GetBitmap(wx.ART_UNDO, wx.ART_TOOLBAR)     # pyright: ignore[reportUnknownMemberType, reportArgumentType]
                    , menuConsts.IDS_TIP_HYP_REJECT)
        self.toolBar_.AddSeparator()

        # Help
        self.helpCombo_ = wx.ComboBox(self.toolBar_, wx.ID_ANY,
                                choices=[
                                        GUIStrings.STR_HELP_CHOOSE,
                                        GUIStrings.STR_HELP_OFFER,
                                        GUIStrings.STR_HELP_ERROR,
                                        GUIStrings.STR_HELP_ERRORS,
                                        GUIStrings.STR_HELP_OBVIOUS_SINGLE,
                                        #GUIStrings.STR_HELP_OBVIOUS_ALL,
                                ],
                                style=wx.CB_DROPDOWN | wx.CB_READONLY)
        self.helpCombo_.SetSelection(0)
        self.toolBar_.AddControl(self.helpCombo_, GUIStrings.STR_TIP_HELP)
        self.toolBar_.AddSeparator()

        # End edition / creation
        self.toolBar_.AddTool(menuConsts.ID_EDIT_END        # pyright: ignore[reportCallIssue, reportUnknownMemberType]
                        , menuConsts.IDS_EDIT_END
                        , wx.ArtProvider.GetBitmap(wx.ART_QUIT, wx.ART_TOOLBAR)    # pyright: ignore[reportUnknownMemberType, reportArgumentType]
                        , menuConsts.IDS_TIP_EDIT_END)
        self.toolBar_.AddTool(menuConsts.ID_EDIT_CANCEL         # pyright: ignore[reportCallIssue, reportUnknownMemberType]
                        , menuConsts.IDS_EDIT_CANCEL
                        , wx.ArtProvider.GetBitmap(wx.ART_DEL_BOOKMARK, wx.ART_TOOLBAR)    # pyright: ignore[reportUnknownMemberType, reportArgumentType]
                        , menuConsts.IDS_TIP_EDIT_CANCEL)

        self.toolBar_.Realize()  # don't forget !!!

    # Theme just changed
    @override
    def themeChanged(self):
        self.SetBackgroundColour(self.canvas_.theme_[GUITheme.colourID.ID_TB_BK].other)
        self.labelMode_.SetForegroundColour(self.canvas_.theme_[GUITheme.colourID.ID_TB_TXT].other)
        self.labelCount_.SetForegroundColour(self.canvas_.theme_[GUITheme.colourID.ID_TB_TXT].other)
        font = wx.Font(pointSize=self.canvas_.theme_.textFont_.size,
                        family=wx.FONTFAMILY_DEFAULT,
                        style=wx.FONTSTYLE_ITALIC if self.canvas_.theme_.textFont_.italic else wx.FONTSTYLE_NORMAL,
                        weight=self.canvas_.theme_.textFont_.weight,
                        faceName = self.canvas_.theme_.textFont_.faceName)
        self.labelMode_.SetFont(font)
        self.labelCount_.SetFont(font)

    # Count of elements changed
    @override
    def countChanged(self, newValue:int):
        if self.canvas_.sudoku_.isOk():
            self.labelCount_.SetLabel(f"  {newValue} / {ARRAY_SIZE}")
        else:
            self.labelCount_.SetLabel("  _ / _")

    # Edition mode changed
    @override
    def modeChanged(self, mode:wxEditionMode):
        if mode == wxEditionMode.MODE_NONE:
            self.hypsCombo_.setColours()

        self.labelMode_.SetLabel(f"{GUIStrings.STR_TOOLBAR}" if mode == wxEditionMode.MODE_NONE
            else f"{GUIStrings.STR_MODE_CREATION if mode == wxEditionMode.MODE_CREATION else GUIStrings.STR_MODE_RESOLUTION}")

        create:bool = (mode == wxEditionMode.MODE_CREATION)
        solve:bool = (mode == wxEditionMode.MODE_RESOLUTION)

        # Hyp. & tags combo
        self.hypsCombo_.Enable(solve)
        self.toolBar_.EnableTool(menuConsts.ID_HYP_VALIDATE, solve)
        self.toolBar_.EnableTool(menuConsts.ID_HYP_REJECT, solve)

        # Help
        self.helpCombo_.Enable(solve)

        self.toolBar_.EnableTool(menuConsts.ID_EDIT_END, solve | create)
        self.toolBar_.EnableTool(menuConsts.ID_EDIT_CANCEL, solve | create)

    #
    # Help
    #

    # User select an help item in the combo
    def _help_onComboSelect(self, event: wx.CommandEvent):
        # handled by canvas panel
        self.canvas_.help_onComboSelect(event)
        self.helpCombo_.Select(0)

    #
    # Hypothesis / tag management
    #

    @override
    def hyp_action(self, todo:wxHypAction, colours: list[hypColourID] | None = None)->bool:
        done:bool = True
        if todo ==  wxHypAction.ACTION_LIST_CLEAR:
            self.hypsPanel_.hyp_clear()
            self.helpCombo_.Select(0)
        else:
            if colours is not None:
                self.hypsCombo_.updateColours(colours)

                if todo != wxHypAction.ACTION_LIST_SET:
                    self.hypsPanel_.hyp_pop()   # or jazz !
            else:
                done = False
        return done

    # User choose an help item in the combo
    def _hyp_onComboSelect(self, event: wx.CommandEvent):
        index:int = self.hypsCombo_.GetSelection()  # pyright: ignore[reportAssignmentType]
        if index != wx.NOT_FOUND:
            data:wxOwnComboData | None = self.hypsCombo_.GetClientData(index)  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
            if data is not None and isinstance(data, wxOwnComboData) and data.id_ != 0 :  # pyright: ignore[reportUnknownMemberType]
                ret: list[hypColourID] | None = self.canvas_.hyp_onComboSelect(data.id_)  # pyright: ignore[reportUnknownArgumentType]
                if ret is not None:
                    self.hypsCombo_.updateColours(ret)

    # End drawings
    #
    def end(self):
        self.canvas_.end()

    # Click on a menu item
    #
    def menu_handleEvent(self, event:wx.MenuEvent):
        menuId = event.GetId()
        match menuId:
            case wx.ID_EXIT:
                self.Destroy()
            case _:
                self.canvas_.menu_handleEvent(event)  # Other events are handled by the canvas panel

# EOF
