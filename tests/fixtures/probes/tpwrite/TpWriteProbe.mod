MODULE TpWriteProbe
    ! CrossArm - TPWrite probe: see tools/make_tpwrite_probe.py.
    CONST num twLimit:=250;
    VAR num twParts:=0;
    VAR num twGap:=0;
    VAR bool twOk:=FALSE;
    VAR string twName:="x";
    VAR robtarget twAt;

    PROC TwSet()
        twParts:=twParts+1;
        twGap:=twGap/3;
        twOk:=NOT twOk;
        twName:=twName+"y";
        twAt:=CRobT(\Tool:=tool0);
    ENDPROC

    PROC TwNum()
        TPWrite "Gap "\Num:=twGap;
    ENDPROC

    PROC TwFixed()
        TPWrite "Gap "+NumToStr(twGap,2)+" mm";
    ENDPROC

    PROC TwRound()
        TPWrite "Round "+NumToStr(twGap,0);
    ENDPROC

    PROC TwFlag()
        TPWrite "Ok: "\Bool:=twOk;
    ENDPROC

    PROC TwOver()
        TPWrite "Over: "\Bool:=twParts>twLimit;
    ENDPROC

    PROC TwText()
        TPWrite "Cell "+twName+" #"+ValToStr(twParts);
    ENDPROC

    PROC TwPos()
        TPWrite "At "\Pos:=twAt.trans;
    ENDPROC

    PROC TwSplit()
        TPWrite "P"+NumToStr(twParts,1)+" G"+NumToStr(twGap,3)+" "+ValToStr(twGap)+" it's";
    ENDPROC

    PROC TwKnown()
        TPWrite "Limit "\Num:=twLimit;
    ENDPROC
ENDMODULE
