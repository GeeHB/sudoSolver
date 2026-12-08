# coding=UTF-8
#
#   File        :   sudoku.py
#
#   Author      :   GeeHB
#
#   Description :   A sudoku array and the associated methods
#

import copy
import math
import os
import pathlib
import random
import threading
from enum import IntEnum
from typing import override

import GUIStrings
from element import element, elementStatus, hypColourID
from ownExceptions import reachedEndOfList, sudokuError
from pointer import (
    ARRAY_SIZE,
    INDEX_MAX,
    LINE_COUNT,
    ROW_COUNT,
    VALUE_MAX,
    VALUE_MIN,
    pointer,
)
from tinySquare import tinySquare


# Array complexity - ie. count of filled elements
#
class arrayComplexity(IntEnum):
    Empty = 0
    Easy = 32
    Medium = 26
    Hard = 17

# List of values and associated count
#
#   This list only contains 9 elements which values are in [0,9]
#
class valueList:
    # Construct the empty list
    def __init__(self):
        self.values_:list[int]=[]
        self.clear()

    # Print the whole list
    def __repr__(self)->str:
        out:str=""
        index:int=1
        for value in self.values_:
            out+=f" [{index}] = {value} -"
            index+=1
        return out[1:-1]

    # Access
    def __getitem__(self, index:int)->int:
        if index < 0 or index>=len(self.values_):
            raise IndexError
        return self.values_[index]

    def __setitem__(self, index:int, value:int):
        if index < 0 or index>=len(self.values_):
            raise IndexError
        if value < 0 or value > VALUE_MAX:
            raise ValueError
        self.values_[index] = value

    # Iterate
    def __iter__(self):
        return iter(self.values_)

    # Clear the list
    def clear(self):
        self.values_=[0 for _ in range(VALUE_MAX)]

#   sudoku : A sudoku array
#
class sudoku(threading.Thread):
    # Construction
    def __init__(self):
        self.elements_:list[element] = []   # elements
        self.nonEmptyCount_:int = 0
        self.complexity_:arrayComplexity = arrayComplexity.Empty
        self.found_:bool = False
        self.numbers_:valueList= valueList()   # count of each element's value

        self.fileName_:str | None = None

        self.attempts_:int = 0
        self.start_:float = 0.0  # Resolution start-time

        random.seed()

    def isOk(self)->bool:
        return (len(self.elements_) == ARRAY_SIZE)

    # Is the array complete ?
    @property
    def completed(self)->bool:
        return (self.nonEmptyCount_ == ARRAY_SIZE)
    @completed.setter
    def completed(self, done:bool):
        if done:
            self.nonEmptyCount_ = ARRAY_SIZE

    # Complexity (for new arrays created from scratch)
    @property
    def complexity(self)->int:
        return self.complexity_
    @complexity.setter
    def complexity(self, newVal:int | None):
        if newVal is not None:
            self.complexity_ = arrayComplexity(newVal)

    # Found a solution ?
    @property
    def found(self)->bool:
        return self.found_
    @found.setter
    def found(self, newVal : bool):
        self.found_ = newVal

    def hasASolution(self):
        self.found = False
        if self.isOk():
            for elmnt in self.elements_:
                if not elmnt.hasASolution():
                    return False
            self.found = True   # !!!
        return self.found

    # # attempts
    @property
    def attempts(self)->int:
        return self.attempts_
    @attempts.setter
    def attempts(self, newVal : int):
        self.attempts_ = newVal

    # filename
    @property
    def filename(self)->str:
        return self.fileName_ if self.fileName_ is not None else ""
    @filename.setter
    def filename(self, newVal : str):
        self.fileName_ = newVal

    # Create an empty array or clear currrent one
    #
    def empty(self):
        if len(self.elements_) > 0:
            for index in range(ARRAY_SIZE):
                self.elements_[index].empty(deep = True) # empty the array
        else:
            for _ in range(ARRAY_SIZE):
                self.elements_.append(element())    # create an empty array
        self.nonEmptyCount_ = 0
        self.numbers_.clear()

    # Is the array empty ?
    #
    def isEmpty(self)->bool:
        if self.isOk():
            for elmt in self.elements_:
                if not elmt.isEmpty():
                    return False        # Just one non-empty is enough !

        self.nonEmptyCount_ = 0;
        return True  # yes (empty or not initialized)

    # Turn all array's elements to 'original'
    #
    # @return : count of element's which status has changed
    #
    def setOriginal(self)->int:
        count:int = 0
        if self.isOk():
            for index in range(ARRAY_SIZE):
                if not self[index].isOriginal():   # don't take into account empty elements !
                    self.elements_[index].setOriginal()
                    count+=1
        return count

    # Clear (empty) an element
    #
    #   index : element's index
    #   deep : if True solution if any is cleared
    #
    #   @return : Previous value
    #
    def clearAt(self, index:int, deep:bool)->int:
        if index in range(ARRAY_SIZE):
            prev:int = self[index].empty(deep)
            if prev > 0:
                self.numbers_[prev-1]-=1    # update counter
                self.nonEmptyCount_-=1
            return prev

        raise IndexError

    # Count of non empty elements
    #
    @property
    def nonEmpty(self)->int:
        return self.nonEmptyCount_
    def nonEmptyItems(self) -> int:
        self.nonEmptyCount_ = ARRAY_SIZE;
        if self.isOk():
            for index in range(ARRAY_SIZE):
                if self.elements_[index].isEmpty():
                    self.nonEmptyCount_-=1
        return self.nonEmptyCount_

    # End of notification(s)
    #
    #   All specific status bits will be removed, except original
    #
    #   @return : count of modified elements
    #
    def notify_end(self):
        count:int = 0
        modified:bool = False
        for elmnt in self.elements_:
            if elmnt.notifying or (not elmnt.isOriginal() and not elmnt.isEmpty()):
                modified = elmnt.modified
                elmnt.status_.assign(elementStatus.STATUS_SET | (elementStatus.STATUS_MODIFIED if modified else 0))
                count+=1
        return count

    # (try to) set a value at the given position
    #   this methods ensures the value is valid for the position
    #
    def setAt(self, position:pointer, val:str, numVal:int | None = None, warn:bool = True) -> bool:
        if len(val) == 1:
            value = int(val)
        else:
            value = 0 if numVal is None else numVal

        # in [0,9] ?
        if value < 0 or value > 9:
            if warn:
                raise sudokuError(
                    f"sudoku::setAt - Value Error : {value} is not in the valid range in ({(position.line + 1)!r},{(position.row + 1)!r})"
                )
            return False

        # Check the line
        if False == self._check_line(position, value):
            if warn:
                raise sudokuError(
                    f"sudoku::setAt - Line value error : value {value} can't be set in ({(position.line + 1)!r},{(position.row + 1)!r})"
                )
            return False

        # Check the row
        if False == self._check_row(position, value):
            if warn:
                raise sudokuError(
                    f"sudoku::setAt - Row value error : value {value} can't be set in ({(position.line + 1)!r},{(position.row + 1)!r})"
                )
            return False

        # Check the tiny-square
        if False == self._check_tinySquare(position, value):
            if warn:
                raise sudokuError(
                    f"sudoku::setAt - Square value error : value {value} can't be set in ({(position.line + 1)!r},{(position.row + 1)!r})"
                )
            return False

        # Set the value
        self.elements_[position.index].setValue(value, status = elementStatus.STATUS_ORIGINAL if value else elementStatus.STATUS_EMPTY)
        self.nonEmptyCount_+=1

        return True

    # Modify the given element's value
    #
    def modifyAt(self, position:pointer, value:int, status:int | None = None, hypColID:hypColourID = hypColourID.NO_HYP, creation:bool = False):
        currentVal:int | None = self.elements_[position.index].num

        if value>0 :
            self.elements_[position.index].num = value
            if status is not None:
                self.elements_[position.index].status_.assign(status | elementStatus.STATUS_MODIFIED)
            if hypColID != hypColourID.NO_HYP:
                self.elements_[position.index].hypothesis = hypColID

            # A new val ?
            if value > 0 and ((currentVal is None) | (currentVal is not None and currentVal == 0)):
                self.nonEmptyCount_+=1
        else:
            self.elements_[position.index].empty(True)
            if currentVal is not None and currentVal > 0:
                self.nonEmptyCount_-=1  # element's value has beeen removed

        if not creation:
            self.numbers_changedValue(currentVal, value)

    #
    #  I O
    #

    # Read a sudoku file
    #
    def file_load(self, fileName:str | None, mustExist:bool, showFileName:bool = True):
        if fileName is None or 0 == len(fileName):
            raise sudokuError("sudoku::file_load - No valid file name") # ???

        if os.path.isdir(fileName):
            raise sudokuError(f"sudoku::file_load - {fileName} is not a valid file")

        self.filename = fileName

        # Open and read the file
        if not self._file_load(fileName, False):
            if True == mustExist:
                raise sudokuError(f"sudoku::file_load - The file '{fileName}' doesn't exist")
            else:
                print(f"New file : '{fileName}'")

    # Read a sudoku file (grid or temp)
    #
    def _file_load(self, fileName:str, readStatus:bool = False, fileComments:list[str] | None = None)->bool:
        self.empty()    # start with empty sudoku
        allOriginal:bool = True
        try:
            with open(fileName) as file:
                pt:pointer = pointer(game=False)
                details:list[str] = []

                if fileComments is not None:
                    fileComments.clear()

                # Read the lines
                for line in file:
                    # Not a comment !
                    if line[0] != GUIStrings.FILE_COMMENTS:
                        if line[len(line) - 1] == "\n":
                            line = line[: len(line) - 1]

                        values = line.split(GUIStrings.FILE_VALUE_SEPARATOR)
                        if ROW_COUNT != len(values):
                            raise sudokuError(
                                f"sudoku::_file_load - Invalid format for line n° {(pt.line + 1)!r} - {len(values)!r} values"
                            )

                        for val in values:
                            if readStatus :
                                details = val.split(GUIStrings.FILE_TEMP_DETAILS_SEP)
                                if len(details) == 4 and self.setAt(pt, details[0]): # = (value, status, hyp. colour)
                                    elmt:element = self[pt.index]
                                    elmt.status_.assign(int(details[1]))
                                    elmt.hypothesis = int(details[2])
                                    elmt.solution = int(details[3])

                                    if not elmt.isOriginal():
                                        allOriginal = False
                            else:
                                self.setAt(pt, val)

                            pt+=1   # Next value
                    else:
                        if fileComments is not None:
                            fileComments.append(line[1:])
        except FileNotFoundError:
            return False

        self.modified = not allOriginal
        self.nonEmptyItems()
        self.numbers_update()
        return True

    # Load a temporay file
    #
    def file_tempLoad(self)->str:
        fileName:str = self._file_tempFileName()
        comments:list[str] = []
        if self._file_load(fileName, readStatus=True, fileComments = comments):
            return "" if len(comments) == 0 else comments[0]
        return ""

    # Save the array in a file
    #
    #   Only 'original' values will be saved
    #
    #   return the name of the saved file or None if an error occured
    #
    def file_save(self, addExtent:str | None = None, fileComments:list[str] | None = None, newFileName:str | None = None)->str | None:
        if not self.isOk():
            return None

        fileName : str = ""

        if newFileName is not None and len(newFileName)>0:
            fileName = newFileName
        else:
            if len(self.filename) == 0:
                return None
            fileName = self.filename

        if addExtent is not None and len(addExtent) > 0:
            extension = pathlib.Path(fileName).suffix
            if len(extension) == 0:
                fileName += addExtent

        return fileName if self._file_save(fileName, fileComments) else None

    # Save the array in a file
    #
    #   @return : True if successfully saved
    #
    def _file_save(self, fileName:str, fileComments:list[str] | None = None, saveStatus:bool = False)->bool:
        if not self.isOk() or len(fileName) == 0 :
            return False
        try:
            with open(fileName, "w") as file:
                # a few comments ?
                if fileComments and len(fileComments):
                    for comment in fileComments:
                        line = GUIStrings.FILE_COMMENTS
                        line += " "
                        line += comment
                        line += "\n"
                        file.write(line)

                # File content
                pt:pointer = pointer(game=False)
                #status:int = 0
                for lIndex in range(LINE_COUNT):
                    line = ""
                    for _ in range(ROW_COUNT):
                        el = self[pt.index]

                        if saveStatus:
                            # val = value, status, hyp. colour, solution
                            line += f"{0 if el.isEmpty() else el.num}{GUIStrings.FILE_TEMP_DETAILS_SEP}"
                            #status = el.status_.value if el.isOriginal() else (0 if el.isEmpty() else (elementStatus.STATUS_SET + elementStatus.STATUS_MODIFIED))
                            line += f"{el.status_.value}{GUIStrings.FILE_TEMP_DETAILS_SEP}{el.hypothesis}{GUIStrings.FILE_TEMP_DETAILS_SEP}"
                            line += f"{0 if el.solution_ is None else el.solution_}"
                        else :
                            line += str(el.num if el.isOriginal() else 0)

                        line += GUIStrings.FILE_VALUE_SEPARATOR
                        pt += 1

                    # add separator
                    line = line[: len(line) - 1]
                    if lIndex < (LINE_COUNT - 1):
                        line += "\n"

                    file.write(line)

            self.filename = fileName
            if not saveStatus:
                self.modified = False

            return True
        except FileNotFoundError:
            # raise sudokuError(f"io error while writing the file '{fileName}'")
            print(f"sudoku::_file_save - io error while writing the file '{fileName}'")
            return False

    # Create a temporay copy of the current array
    #
    #  hypColours : string containing list of hyps. colours
    #
    def file_tempSave(self, hypColours:str|None = None)->bool:
        comments:list[str]=[]
        if hypColours is not None and len(hypColours)>1:
            comments.append(hypColours)

        self.notify_end()

        fileName:str = self._file_tempFileName()
        return self._file_save(fileName, fileComments=comments, saveStatus=True)

    # Get the temp file name
    #
    def _file_tempFileName(self)->str:
        baseDir = pathlib.Path(__file__).resolve().parent
        fullPath = baseDir / GUIStrings.FILE_TEMP_NAME
        return str(fullPath)


    # Does the temp file exist ?
    #
    def file_tempExists(self)->bool:
        filePath:pathlib.Path = pathlib.Path(self._file_tempFileName())
        return filePath.exists()

    # Remode the temp file
    #
    def file_tempRemove(self):
        filePath:pathlib.Path = pathlib.Path(self._file_tempFileName())
        filePath.unlink(missing_ok=True)

    #
    # Changes
    #

    @property
    def modified(self)->bool:
        if self.isOk():
            for elmt in self.elements_:
                if elmt.modified:
                    return True         # one is enough !!!
        return False

    @modified.setter
    def modified(self, set:bool):
        if self.isOk() and not set:     # cleat the status bit in every elements
            for elmt in self.elements_:
                elmt.modified = False

    #
    # Array
    #

    # Create a new array
    #
    def new(self, compl:int | None):
        self.empty()

        if compl is None or compl == arrayComplexity.Empty.value:
            self.complexity_ = arrayComplexity.Empty
        else:
            self.complexity = compl

            # Generate a new fully original array
            self._new()
            for index in range(ARRAY_SIZE):
                self.elements_[index].setOriginal();

            self._new_removeElements()

            # done
            self.nonEmptyItems()
            self.numbers_update()
            self.found = True

        self.numbers_update()
        self.modified = False

    def _new(self):
        emptyPos:int | None = self.new_findEmptyPosition()
        if emptyPos is not None:
            numbers:list[int] = list(range(VALUE_MIN, VALUE_MAX + 1))
            random.shuffle(numbers)

            pos:pointer = pointer(emptyPos)
            for number in numbers:

                if self.checkValue(pos, number):
                    self.modifyAt(pos, number, elementStatus.STATUS_SET, creation=True)

                    if self._new():
                        return True

                    self[emptyPos].empty(True)  # Backtracking

            return False
        return True # The array is full !!!

    # Find the first empty position
    #
    def new_findEmptyPosition(self)->int | None:
        for index in range(ARRAY_SIZE):
            if self[index].isEmpty():
                return index
        return None

    # Create a new array
    #
    """
    def new_old(self, compl:int | None):
        self.empty()

        if compl is None or compl == arrayComplexity.Empty.value:
            self.complexity_ = arrayComplexity.Empty
        else:
            self.complexity = compl

            # Step 1 - Start from a complete (new) sudoku
            try:
                _ = self.resolve_singleThreaded()
            except reachedEndOfList:
                # Found a solution !!!
                pass

            # Step 2 : shuffle elements
            self._new_shuffleValues()

            # Step 3 : rearrange columns
            self._new_shuffleColumns()

            # Step 4: rearrange rows
            self._new_shuffleRows();

            # Step 5 : rearrange block of columns
            self._new_shuffleColumnBlocks();

            # Step 6 : rearrange block of lines
            self._new_shuffleRowBlocks();

            # Step 7 : all elements are "original"
            for index in range(ARRAY_SIZE):
                self.elements_[index].setOriginal();

            # Step 8 : remove elements according to complexite
            self._new_removeElements()

            # Update non-empty elements counter
            self.nonEmptyItems()

            # done
            self.found = True

        self.modified = False
    """

    # Remove elements according to complexity
    #
    def _new_removeElements(self):
        clues = ARRAY_SIZE
        while clues > self.complexity :
            index = random.randint(0, ARRAY_SIZE - 1)

            if not self.elements_[index].isEmpty() :
                _ = self.elements_[index].empty(deep = False)
                clues-=1

        return clues

    """
    # _new_shuffleValues() : randomly shuffle elements' values
    #
    def _new_shuffleValues(self):
        for first in range(VALUE_MIN, VALUE_MAX + 1):
            self._new_swapValues(first, random.randint(1, VALUE_MAX))

    # _new_shuffleColumns() : randomly shuffle 2 columns in the same block
    #
    def _new_shuffleColumns(self):
        colOff = 0
        for _ in range(3):
            for colID in range(3):
                self._new_swapColumns(colID + colOff, colOff + random.randint(0, 2))

            colOff+=3;  # Next block

    # _new_shuffleRows() : randomly shuffle 2 rows in the same block
    #
    def _new_shuffleRows(self):
        rowOff =0
        for _ in range(3):
            for rowID in range(3):
                self._new_swapRows(rowID + rowOff, random.randint(0, 2) + rowOff);

            rowOff+=3;  # Next block

    # _new_shuffleColumnBlocks() : randomly shuffle 2 blocks of 3 columns
    #
    def _new_shuffleColumnBlocks(self):
        for blockID in range(3):
            self._new_swapColumnBlocks(blockID, random.randint(0, 2))

    # _new_shuffleRowBlocks() : randomly shuffle 2 blocks of 3 rows
    #
    def _new_shuffleRowBlocks(self):
        for blockID in range(3):
            self._new_swapRowBlocks(blockID, random.randint(0, 2))

    # _new_swapValues() : Swap 2 values in the whole array
    #
    #  @first : value to replace by @second
    #  @second : value to replace by @first
    #
    def _new_swapValues(self, first:int, second:int):
        if first != second:
            for index in range(ARRAY_SIZE):
                if self.elements_[index].num == first:
                    self.elements_[index].num = second
                else:
                    if self.elements_[index].num == second:
                        self.elements_[index].num = first

    # _new_swapColumns() : Swap the elements of 2 columns
    #
    #  @fCol : col ID to swap with @sCol
    #  @sCol : col ID to swap with @fcol
    #
    def _new_swapColumns(self, fCol:int, sCol:int):
        if fCol != sCol:
            first:pointer = pointer()
            second:pointer = pointer()

            first.moveTo(0, fCol);
            second.moveTo(0, sCol);

            for _ in range(VALUE_MAX):
                oValue : int | None = self.elements_[first.index].num;
                self.elements_[first.index].num = self.elements_[second.index].num
                self.elements_[second.index].num = oValue

                # Next line
                first.incLine();
                second.incLine();

    # _new_swapRows() : Swap the elements of 2 rows
    #
    #  @fRow : row ID to swap with @sRow
    #  @sRow : row ID to swap with @fRow
    #
    def _new_swapRows(self, fRow:int, sRow:int):
        if fRow != sRow:
            first:pointer = pointer()
            second:pointer = pointer()

            first.moveTo(fRow, 0);
            second.moveTo(sRow, 0);

            for _ in range(VALUE_MAX):
                oValue = self.elements_[first.index].num
                self.elements_[first.index].num = self.elements_[second.index].num
                self.elements_[second.index].num = oValue

                # Next row
                first.incRow();
                second.incRow();

    # _new_swapColumnBlocks() : Swap blocks of 3 contiguous columns
    #
    def _new_swapColumnBlocks(self, fColBlock:int, sColBlock:int):
        if fColBlock != sColBlock:
             for colID in range(3):
                self._new_swapColumns(fColBlock * 3 + colID, sColBlock * 3 + colID);

    # _new_swapRowBlocks() : Swap blocks of 3 contiguous rows
    #
    def _new_swapRowBlocks(self, fRowBlock:int, sRowBlock:int):
        if fRowBlock != sRowBlock:
             for rowID in range(3):
                self._new_swapRows(fRowBlock * 3 + rowID, sRowBlock * 3 + rowID);
    """

    # Update count for each number
    #
    def numbers_update(self):
        self.numbers_.clear()
        for elmt in self.elements_:
            if not elmt.isEmpty():
                self.numbers_[elmt.value_ - 1]+=1

    # An element changed its value
    def numbers_changedValue(self, orig:int | None, dest:int | None):
        if orig != dest:
            if orig is not None:
                self.numbers_[orig-1]-=1

            if dest is not None:
                self.numbers_[dest-1]+=1

    # Get the list of possible values at a given position
    #
    def getAllowedValues(self, position:pointer)->list[int]:
        values:list[int] = []
        for value in range(VALUE_MIN, VALUE_MAX+1):
            if self.checkValue(position, value):
                # This value can be used
                values.append(value)

        # return the list
        return values

    # Can we put the value at the current position ?
    #
    def checkValue(self, position:pointer, value:int)->bool:
        return (
            self._check_line(position, value)
            and self._check_row(position, value)
            and self._check_tinySquare(position, value)
        )

    #   => in the line ?
    def _check_line(self, position:pointer, value:int)->bool:
        idFirst:int = position.line * ROW_COUNT
        for tIndex in range(ROW_COUNT):
            if self.elements_[tIndex + idFirst].num == value:
                return False
        return True # not found

    #  => in the row ?
    def _check_row(self, position:pointer, value:int)->bool:
        idFirst:int = position.row
        for tIndex in range(LINE_COUNT):
            if self.elements_[tIndex * ROW_COUNT + idFirst].num == value:
                return False
        # yes
        return True

    #  => in the tiny-square ?
    def _check_tinySquare(self, position:pointer, value:int)->bool:
        # Search in my tiny-square
        mySquare:tinySquare = tinySquare(position.squareID)
        return False == mySquare.inMe(self.elements_, value)

    # Accept all the modified values
    #
    #   @editionMode : True if in edition or creation mode
    #
    #   In edition mode (editionMode = True) all values are 'original'
    #   whereas in resolution mode (editionMode = False) all tagged values
    #   will have their tag removed
    #
    #  @return : count of elements concerned
    #
    def edit_acceptAll(self, editionMode:bool)->int:
        if editionMode:
            return self.setOriginal()

        count:int = 0
        for index in range(ARRAY_SIZE):
            if self.elements_[index].hypothesis != hypColourID.NO_HYP:
                self.elements_[index].hypothesis = hypColourID.NO_HYP
                count+=1
        return count

    # Reject all the modified values
    #
    #  When rejected, all elements will be cleared
    #
    #  @return : count of elements concerned
    #
    def edit_rejectAll(self)->int:
        count:int = 0
        prev:int = 0
        for elmt in self.elements_:
            if not elmt.isOriginal():
                prev = elmt.empty(False)  # keep solution if exists
                if prev>0:
                    self.numbers_[prev-1]-=1
                count+=1

        return count

    # Find the next possible value for an element (greater than the current one)
    #
    def findNextValue(self, position : pointer, val : int)->int:
        nextVal:int = position.incValue(val)
        while val != nextVal:
            if self.checkValue(position, nextVal):
                return nextVal
            # try the next value
            nextVal = position.incValue(nextVal)

        return nextVal

    # Find the lowest possible value for an element
    #
    def findPreviousValue(self, position : pointer, val : int)->int:
        nextVal:int = position.decValue(val)
        while val != nextVal:
            if self.checkValue(position, nextVal):
                # found it
                return nextVal

            # may be the prev ?
            nextVal = position.decValue(nextVal)

        # No other possible value (than the initial)
        return nextVal

    #
    # Help
    #

    # Offer a value
    #
    # @return : index of element or -1 if not found
    def help_offerValue(self)->int:
        index:int=-1
        count:int = ARRAY_SIZE - self.nonEmptyItems()
        if count>0:
            id = 1 if count == 1 else random.randint(0, count-1) + 1
            index = -1
            while id > 0 :
                index+=1
                if self[index].isEmpty():
                    id-=1
            self.nonEmptyCount_+=1

        if index != -1 :
            val = self[index].revealSolution()
            if val is not None and val>0 :
                self.numbers_[val-1]+=1
        return index

    # Get an error in the current array
    #
    #   @return : random index of an error, -1 if no error found
    #
    def help_singleError(self)->int:
        index:int = -1
        count:int = self.help_errorCount()
        if count > 0:
            id = 1 if count == 1 else random.randint(0, count-1) + 1
            index=-1
            while id>0 :
                index+=1
                if self[index].isInvalid():
                    id-=1
        return index

    # Get error count in the current array
    #
    def help_errorCount(self)->int:
        errors:int = 0
        for elmnt in self.elements_:
            if elmnt.isInvalid():
                errors+=1
        return errors

    #
    # Coloured hypotheses & manual solving process
    #

    #  Accept all the hypothese's values
    #
    #  All elements with the @colFrom colour
    #  will have their colour changed to the @colTo colour
    #
    #  @colFrom : Original hyp. col.
    #  @colTo : Dest. hyp. colour (or 0 if definitivly accepted)
    #
    #  @return : Count of elements whose colour have changed
    #
    def hyp_accept(self, colFrom:int , colTo:int)->int:
        count:int = 0
        if colFrom != colTo and colFrom != hypColourID.NO_HYP:
            for elmnt in self.elements_:
                if colFrom == elmnt.hypothesis:
                    elmnt.hypothesis = colTo
                    count+=1

        return count

    # Reject all the values linked to the hypothesis
    #
    #  When rejected, all elements with the @colFrom  hyp. colour
    #  will be cleared
    #
    #  @colFrom : Colour of rejected elements
    #
    #  @return : count of elements concerned
    #
    def hyp_reject(self, colFrom:int)->int:
        count:int = 0
        prev:int = 0
        if colFrom != hypColourID.NO_HYP:
            for elmnt in self.elements_:
                if colFrom == elmnt.hypothesis:
                    prev = elmnt.empty(False)  # keep soluce if any
                    if prev>0:
                        self.numbers_[prev-1]-=1
                    count+=1

        return count

    #
    #   Obvious values
    #

    # Search and set an obvious value in the sudoku
    #
    #   @return : the id of an obvious value or -1 if none found
    #
    def obvious_findSingleValue(self)->int:
        res:tuple[int,int] = self.obvious_findValues(False)
        if res[0] != 1 :
            return -1

        val = self[res[1]].num
        #print(f"id : {res[1]} - value : {val}")
        if val is not None and val > 0:
            self.numbers_[val-1]+=1
        return res[1]

    # Search and set all the possible obvious values in the sudoku
    #
    #   @searchAll : True (default) if all values are to be found, False if just one
    #
    #   @return : the tuple (# of values found (and set), id of first found value or -1 if none)
    #
    def obvious_findValues(self, searchAll:bool = True)->tuple[int,int]:
        found:int = 0
        foundPos:int = -1
        id:int = -1
        position:pointer = pointer()

        for _ in range(INDEX_MAX):
            if self.elements_[position.index].isEmpty():
                # Try to set a single value at this empty place
                value = self._obvious_checkValue(position)

                if value is not None:
                    # One more obvious value !!!!
                    self.elements_[position.index].setValue(
                        value, elementStatus.STATUS_OBVIOUS | elementStatus.STATUS_NOTIFYING | elementStatus.STATUS_MODIFIED
                    )

                    if -1 == id:
                        id = position.index

                    if searchAll == False:
                        self.nonEmptyCount_+=1
                        return (1 , position.index)      # First obvious val. found

                    found += 1
            else:
                value = self.elements_[position.index].num

                if value is not None :
                    # Can we put this value on another line ?
                    foundPos = self._obvious_setValueInLines(position, value)
                    if foundPos >= 0:
                        if -1 == id:
                            id = foundPos

                        if searchAll == False:
                            self.nonEmptyCount_+=1
                            return (1 , foundPos)      # First obvious val. found

                        found+=1

                    # ... or/and put it in another col ?
                    foundPos = self._obvious_setValueInRows(position, value)
                    if foundPos >= 0:
                        if -1 == id:
                            id = foundPos

                        if searchAll == False:
                            self.nonEmptyCount_+=1
                            return (1 , foundPos)      # First obvious val. found

                        found+=1

            # Next pos.
            position += 1

        # End of search loop
        self.nonEmptyCount_+=found
        return (found, id)

    # Is there an obvious value for the given position ?
    #
    #  @position : position to check
    #
    #  @return : the value (if just one possible) or None
    #
    def _obvious_checkValue(self, position:pointer)-> int | None:
        value : int | None = None
        for test in range(VALUE_MIN, VALUE_MAX + 1):
            if self.checkValue(position, test):
                # This value can be used
                if value:
                    # already a possible value at this pos.
                    # => not a unique value
                    return None
                value = test

        # Finish
        return value

    # Try to put the value in another line
    #
    #   @return : pos. id of a value or -1 if none found
    #
    def _obvious_setValueInLines(self, position:pointer, value:int)->int:
        # "little" squares IDs for this line
        modID:int = position.squareID % 3
        if 0 == modID:
            firstSquare = tinySquare(position.squareID + 1)
            secondSquare = tinySquare(position.squareID + 2)
        else:
            if 1 == modID:
                # centered
                firstSquare = tinySquare(position.squareID - 1)
                secondSquare = tinySquare(position.squareID + 1)
            else:
                # on the right
                firstSquare = tinySquare(position.squareID - 2)
                secondSquare = tinySquare(position.squareID - 1)

        # Is the value already in theses squares ?
        firstPos:tuple[int | None ,int | None] = firstSquare.findValue(self.elements_, value)
        secondPos:tuple[int | None, int | None] = secondSquare.findValue(self.elements_, value)

        # None of them or both of them
        if (firstPos[0] is None and secondPos[0] is None) or (
            not firstPos[0] is None and not secondPos[0] is None
        ):
            return -1

        # Just one square misses the value => we'll try to put this value in the correct line
        #
        #   The sum of the 3 lineID is a consts and we know 2 oh them
        #
        candidateLine:int = 0
        candidate:tinySquare = firstSquare
        if firstPos[0] is None:
            if secondPos[0] is not None :
                candidateLine = (
                    2 * (firstSquare.topLine() + 1) - secondPos[0] - position.line + 1
                )
        else:
            candidate = secondSquare
            candidateLine = (
                2 * (secondSquare.topLine() + 1) - firstPos[0] - position.line + 1
            )

        # Try to put the value ...
        #
        foundPos = None
        pos = pointer(index=0)
        pos.moveTo(candidateLine, candidate.topRow())

        try:
            for _ in range(tinySquare.TINY_ROW_COUNT):
                if self.elements_[pos.index].isEmpty() and self.checkValue(
                    pos, value
                ):
                    if None != foundPos:
                        # Already a candiate => not obvious
                        return -1
                    foundPos = copy.deepcopy(pos)  # // copy constructor

                # Next row
                pos += 1
        except (reachedEndOfList):  # Might go out of range and raise reachedEndOfList exception
            pass

        # Did we find a position ?
        if foundPos is not None:
            # Yes !!!
            self.elements_[foundPos.index].setValue(value, elementStatus.STATUS_OBVIOUS | elementStatus.STATUS_NOTIFYING  | elementStatus.STATUS_MODIFIED)
            return foundPos.index

        # No ...
        return -1

    # Try to put the value in another row
    #
    #   @return : pos. id of a value or -1 if none found
    #
    def _obvious_setValueInRows(self, position:pointer, value:int)->int:
        # "little" squares IDs for this line
        modID:int = math.floor(position.squareID / 3)
        if 0 == modID:
            # At the top pos
            firstSquare = tinySquare(position.squareID + tinySquare.TINY_ROW_COUNT)
            secondSquare = tinySquare(position.squareID + 2 * tinySquare.TINY_ROW_COUNT)
        else:
            if 1 == modID:
                # centered
                firstSquare = tinySquare(
                    position.squareID - tinySquare.TINY_ROW_COUNT
                )
                secondSquare = tinySquare(
                    position.squareID + tinySquare.TINY_ROW_COUNT
                )
            else:
                # on the bottom
                firstSquare = tinySquare(
                    position.squareID - 2 * tinySquare.TINY_ROW_COUNT
                )
                secondSquare = tinySquare(
                    position.squareID - 1 * tinySquare.TINY_ROW_COUNT
                )

        # Is the value already in theses squares ?
        firstPos = firstSquare.findValue(self.elements_, value)
        secondPos = secondSquare.findValue(self.elements_, value)

        # None of them or both of them
        if (firstPos[0] is None and secondPos[0] is None) or (
            not firstPos[0] is None and not secondPos[0] is None
        ):
            return -1

        # Just one square misses the value => we'll try to put this value in the correct line
        #
        #   The sum of the 3 lineID is a consts and we know 2 of them
        #
        candidateRow:int = 0
        candidate:tinySquare = firstSquare
        if firstPos[0] is None:
            if secondPos[1] is not None:
                candidateRow = (
                    2 * (firstSquare.topRow() + 1) - secondPos[1] - position.row + 1
                )
        else:
            if firstPos[1] is not None:
                candidate = secondSquare
                candidateRow = (
                    2 * (secondSquare.topRow() + 1) - firstPos[1] - position.row + 1
                )

        # Try to put the value ...
        #
        foundPos = None
        pos = pointer(index=0)
        pos.moveTo(candidate.topLine(), candidateRow)

        try:
            for _ in range(tinySquare.TINY_LINE_COUNT):
                if self.elements_[pos.index].isEmpty() and self.checkValue(
                    pos, value
                ):
                    if None != foundPos:
                        # Already a candiate => not obvious
                        return -1

                    foundPos = copy.deepcopy(pos)

                # Next line
                pos += ROW_COUNT  # Might go out of range and raise reachedEndOfList exception
        except reachedEndOfList:
            pass

        # Did we find a valid position ?
        if foundPos is not None:
            # Yes !!!
            self.elements_[foundPos.index].setValue(value, elementStatus.STATUS_OBVIOUS | elementStatus.STATUS_NOTIFYING  | elementStatus.STATUS_MODIFIED)
            return foundPos.index

        # No ...
        return -1

    #
    #  Resolution
    #
    #

    #
    # Solve the sudoku (internal method without exceptions handling)
    #

    # Single Threaded mode (default)
    #
    def resolve_singleThreaded(self):
        candidate:int = 0
        position:pointer = pointer(game=True)
        position = self._resolve_findFirstEmptyPos(position)
        self.attempts = 0

        # All the elements "before" the current position are set with possible/allowed values
        # we'll try to put the "candidate" value at the current position
        while True:
            candidate += 1
            if candidate > VALUE_MAX:
                # No possible value found at this position
                # we'll have to go backward, to the last value setted
                position = self._resolve_previousPos(position)

                # candidate value = prev. value (incremented at next occurence)
                candidate = self.elements_[position.index].empty(deep = False)
            else:
                # Try to put the "candidate" value at current position
                #
                if True == self.checkValue(position, candidate):
                    self.attempts = self.attempts + 1

                    self.elements_[position.index].setValue(candidate)

                    # Go to the next "empty" position
                    position = self._resolve_findFirstEmptyPos(position)

                    # At the next pos., we always try the lowest possible value
                    candidate = 0

    # Multi-threaded mode
    #
    def resolve_multiThreaded(self):
        threading.Thread.__init__(self)  # Create the new thread
        self.start()  # start the thread (ie. call run() method )

    # Single Threaded mode as a generator
    #
    def resolve_singleThreadGenerator(self, step : int = 100):
        candidate:int = 0
        position:pointer = pointer(game=True)
        position = self._resolve_findFirstEmptyPos(position)

        self.attempts = 0
        self.found = False

        try:
            while True:
                candidate += 1
                if candidate > VALUE_MAX:
                    # No possible value found at this position
                    # we'll have to go backward, to the last value setted
                    position = self._resolve_previousPos(position)

                    # candidate value = prev. value (incremented at next occurence)
                    candidate = self.elements_[position.index].empty(deep = False)

                    #yield False # Going back
                else:
                    # Try to put the "candidate" value at current position
                    #
                    if True == self.checkValue(position, candidate):
                        self.attempts = self.attempts + 1

                        self.elements_[position.index].setValue(candidate)

                        if self.attempts_ % step == 0 :
                            yield True  # Forwarding

                        # Go to the next "empty" position
                        position = self._resolve_findFirstEmptyPos(position)

                        # At the next pos., we always try the lowest possible value
                        candidate = 0

        except reachedEndOfList:
            self.found = True
        except IndexError:
            # No solution found
            self.found = False

    # Find the next empty pos.
    #
    #   Returns a pointer to the found position
    #   An exception reachedEndOfList is raised when the sudoku is full (the game is over and a solution has been found)
    #
    def _resolve_findFirstEmptyPos(self, start:pointer)->pointer:
        newPos:pointer = copy.deepcopy(start)
        while not self.elements_[newPos.index].isEmpty():
            newPos += 1

        # Done
        return newPos

    # Returns to the previous position
    #
    #   Returns a pointer to the found position
    #   An IndexError exception is raised when the pointer is out of the array (index -1)
    #   No solution for the sudoku
    #
    def _resolve_previousPos(self, current:pointer)->pointer:
        newPos:pointer = copy.deepcopy(current)
        self.elements_[newPos.index].empty(deep = False)
        newPos-=1

        # Don't touch "Original" nor "Obvious" values
        while not self.elements_[newPos.index].isChangeable():
            newPos -= 1

        # Ok
        return newPos

    # Return to the "original" state
    #
    def revert(self):
        for elmt in self.elements_:
            if not elmt.isOriginal():
                elmt.empty(deep = False)
                self.nonEmptyCount_-=1
        self.numbers_update()
    #
    # Method overloaded from threading.Thread
    #

    # Where all the stuff is done by the "new" thread
    #
    @override
    def run(self):
        # Exceptions should be catched by the callling thread !
        try:
            self.resolve_singleThreaded()
        except reachedEndOfList:
            # Found a solution !!!
            self.found = True
        except IndexError:
            # No solution found
            self.found = False

    #
    # operators override
    #

    # Count of elements in the array
    #
    def __len__(self):
        return len(self.elements_)

    # Accessing an element
    #
    def __getitem__(self, index: int):
        if index < 0 or index>=len(self.elements_):
            raise IndexError
        return self.elements_[index]

    # Convert current array to a printable string
    #
    @override
    def __str__(self)->str:
        return self.toStr()

    def toStr(self, showSoluce:bool = False)->str:
        output:str = ""
        if self.isOk() :
            position:pointer = pointer(game=False)
            for _ in range(LINE_COUNT):
                output+="\n"
                for _ in range(ROW_COUNT):
                    currentElement=self.elements_[position.index]
                    value=currentElement.solution if showSoluce else currentElement.num
                    output+=f" {"-" if (value is None or value == 0) else str(value)} "
                    position+=1
            output+="\n"
        return output
# EOF
