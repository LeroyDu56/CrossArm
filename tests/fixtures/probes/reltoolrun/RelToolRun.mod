MODULE RelToolRun
    ! CrossArm - RelTool() displaced at run time: see tools/make_reltool_run_probe.py.
    PERS tooldata tProbe:=[TRUE,[[10,-5,120],[1,0,0,0]],[1,[0,0,50],[1,0,0,0],0,0,0]];
    PERS wobjdata wProbe:=[FALSE,TRUE,"",[[1100,-150,650],[0.996195,0,0,0.087156]],[[0,0,0],[1,0,0,0]]];
    CONST robtarget pA:=[[60,20,250],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    CONST robtarget pB:=[[180,120,250],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    CONST robtarget pOwn:=[[120,40,240],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    PERS wobjdata wShift:=[FALSE,TRUE,"",[[1080,-120,640],[1,0,0,0]],[[0,0,0],[1,0,0,0]]];
    PERS wobjdata wPlain:=[FALSE,TRUE,"",[[1080,-120,640],[1,0,0,0]],[[0,0,0],[1,0,0,0]]];
    PERS wobjdata wShifted:=[FALSE,TRUE,"",[[1080,-120,640],[1,0,0,0]],[[10,-20,5],[0.9961947,0,0,0.0871557]]];
    CONST pose peShift:=[[10,-20,5],[0.9961947,0,0,0.0871557]];
    CONST pose peDown:=[[0,0,5],[1,0,0,0]];
    VAR num nDepth:=0;
    VAR num nSide:=0;

    PROC RtSet()
        nDepth:=12;
        nSide:=-7;
    ENDPROC

    PROC RtWith(PERS tooldata tWith,num nAt)
        MoveL RelTool(pOwn,nAt,0,-10),v200,fine,tWith\WObj:=wProbe;
    ENDPROC

    PROC RtShift(\pose Shift)
        IF Present(Shift) wShift.oframe:=Shift;
        MoveL pOwn,v200,fine,tProbe\WObj:=wShift;
    ENDPROC

    PROC RtDown(pose pD)
        MoveL Offs(pA,0,0,pD.trans.z),v200,fine,tProbe\WObj:=wProbe;
    ENDPROC

    PROC RelRun()
        RtSet;
        FOR i FROM 1 TO 3 DO
            MoveL RelTool(pA,i*15,0,-20-nDepth),v200,fine,tProbe\WObj:=wProbe;
            MoveL RelTool(pA,nSide,i*10,-nDepth\Rz:=25),v200,fine,tProbe\WObj:=wProbe;
            MoveJ RelTool(pB,0,-i*5,nDepth-30\Rx:=6\Ry:=-4\Rz:=10),v1000,fine,tProbe\WObj:=wProbe;
        ENDFOR
        RtWith tProbe,8;
        RtShift;
        RtShift\Shift:=peShift;
        RtShift;
        RtDown peDown;
    ENDPROC

    PROC RelDirect()
        MoveL RelTool(pA,1*15,0,-20-(12)),v200,fine,tProbe\WObj:=wProbe;
        MoveL RelTool(pA,(-7),1*10,-(12)\Rz:=25),v200,fine,tProbe\WObj:=wProbe;
        MoveJ RelTool(pB,0,-1*5,(12)-30\Rx:=6\Ry:=-4\Rz:=10),v1000,fine,tProbe\WObj:=wProbe;
        MoveL RelTool(pA,2*15,0,-20-(12)),v200,fine,tProbe\WObj:=wProbe;
        MoveL RelTool(pA,(-7),2*10,-(12)\Rz:=25),v200,fine,tProbe\WObj:=wProbe;
        MoveJ RelTool(pB,0,-2*5,(12)-30\Rx:=6\Ry:=-4\Rz:=10),v1000,fine,tProbe\WObj:=wProbe;
        MoveL RelTool(pA,3*15,0,-20-(12)),v200,fine,tProbe\WObj:=wProbe;
        MoveL RelTool(pA,(-7),3*10,-(12)\Rz:=25),v200,fine,tProbe\WObj:=wProbe;
        MoveJ RelTool(pB,0,-3*5,(12)-30\Rx:=6\Ry:=-4\Rz:=10),v1000,fine,tProbe\WObj:=wProbe;
        MoveL RelTool(pOwn,8,0,-10),v200,fine,tProbe\WObj:=wProbe;
        MoveL pOwn,v200,fine,tProbe\WObj:=wPlain;
        MoveL pOwn,v200,fine,tProbe\WObj:=wShifted;
        MoveL pOwn,v200,fine,tProbe\WObj:=wShifted;
        MoveL Offs(pA,0,0,5),v200,fine,tProbe\WObj:=wProbe;
    ENDPROC
ENDMODULE
