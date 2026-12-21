MODULE UfmecProbe
    ! CrossArm - probe of ufmec with ufprog TRUE: see tools/make_ufmec_probe.py.
    CONST jointtarget umHome:=[[0,0,0,0,-90,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    PERS tooldata umStat:=[FALSE,[[1100,50,1100],[0,1,0,0]],[1,[0,0,1],[1,0,0,0],0,0,0]];
    CONST robtarget umP1:=[[0,0,0],[1,0,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    CONST robtarget umP2:=[[20,-30,10],[1,0,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    CONST robtarget umF1:=[[800,50,800],[0,1,0,0],[0,0,0,0],[9E+09,9E+09,9E+09,9E+09,9E+09,9E+09]];
    PERS wobjdata umFe:=[FALSE,TRUE,"",[[300,0,200],[1,0,0,0]],[[0,0,0],[1,0,0,0]]];
    PERS wobjdata umFm:=[FALSE,TRUE,"ROB_1",[[300,0,200],[1,0,0,0]],[[0,0,0],[1,0,0,0]]];
    PERS wobjdata umFx:=[FALSE,TRUE,"NOSUCH",[[300,0,200],[1,0,0,0]],[[0,0,0],[1,0,0,0]]];
    PERS wobjdata umHe:=[TRUE,TRUE,"",[[0,0,100],[1,0,0,0]],[[0,0,0],[1,0,0,0]]];
    PERS wobjdata umHm:=[TRUE,TRUE,"ROB_1",[[0,0,100],[1,0,0,0]],[[0,0,0],[1,0,0,0]]];
    PERS wobjdata umHx:=[TRUE,TRUE,"NOSUCH",[[0,0,100],[1,0,0,0]],[[0,0,0],[1,0,0,0]]];
    VAR iodev f;
    VAR robtarget r;

    PROC Put(string s,robtarget q)
        Write f, s+" x " \Num:=Round(q.trans.x\Dec:=2);
        Write f, s+" y " \Num:=Round(q.trans.y\Dec:=2);
        Write f, s+" z " \Num:=Round(q.trans.z\Dec:=2);
        Write f, s+" q1 " \Num:=Round(Abs(q.rot.q1)\Dec:=4);
        Write f, s+" q2 " \Num:=Round(Abs(q.rot.q2)\Dec:=4);
    ENDPROC

    PROC UmMoves()
        MoveAbsJ umHome,v1000,fine,tool0;
        MoveJ Offs(umF1,0,0,-100),v1000,fine,tool0\WObj:=umFe;
        MoveL umF1,v200,fine,tool0\WObj:=umFe;
        WaitRob \InPos;
        WaitTime 0.3;
        r:=CRobT(\Tool:=tool0\WObj:=wobj0);
        Put "umFe_umF1_flange", r;
        r:=CRobT(\Tool:=tool0\WObj:=umFe);
        Put "umFe_umF1_back", r;
        MoveL umF1,v200,fine,tool0\WObj:=umFm;
        WaitRob \InPos;
        WaitTime 0.3;
        r:=CRobT(\Tool:=tool0\WObj:=wobj0);
        Put "umFm_umF1_flange", r;
        r:=CRobT(\Tool:=tool0\WObj:=umFm);
        Put "umFm_umF1_back", r;
        MoveL umF1,v200,fine,tool0\WObj:=umFx;
        WaitRob \InPos;
        WaitTime 0.3;
        r:=CRobT(\Tool:=tool0\WObj:=wobj0);
        Put "umFx_umF1_flange", r;
        r:=CRobT(\Tool:=tool0\WObj:=umFx);
        Put "umFx_umF1_back", r;
        MoveL umP1,v200,fine,umStat\WObj:=umHe;
        WaitRob \InPos;
        WaitTime 0.3;
        r:=CRobT(\Tool:=tool0\WObj:=wobj0);
        Put "umHe_umP1_flange", r;
        r:=CRobT(\Tool:=umStat\WObj:=umHe);
        Put "umHe_umP1_back", r;
        MoveL umP2,v200,fine,umStat\WObj:=umHe;
        WaitRob \InPos;
        WaitTime 0.3;
        r:=CRobT(\Tool:=tool0\WObj:=wobj0);
        Put "umHe_umP2_flange", r;
        r:=CRobT(\Tool:=umStat\WObj:=umHe);
        Put "umHe_umP2_back", r;
        MoveL umP1,v200,fine,umStat\WObj:=umHm;
        WaitRob \InPos;
        WaitTime 0.3;
        r:=CRobT(\Tool:=tool0\WObj:=wobj0);
        Put "umHm_umP1_flange", r;
        r:=CRobT(\Tool:=umStat\WObj:=umHm);
        Put "umHm_umP1_back", r;
        MoveL umP2,v200,fine,umStat\WObj:=umHm;
        WaitRob \InPos;
        WaitTime 0.3;
        r:=CRobT(\Tool:=tool0\WObj:=wobj0);
        Put "umHm_umP2_flange", r;
        r:=CRobT(\Tool:=umStat\WObj:=umHm);
        Put "umHm_umP2_back", r;
        MoveL umP1,v200,fine,umStat\WObj:=umHx;
        WaitRob \InPos;
        WaitTime 0.3;
        r:=CRobT(\Tool:=tool0\WObj:=wobj0);
        Put "umHx_umP1_flange", r;
        r:=CRobT(\Tool:=umStat\WObj:=umHx);
        Put "umHx_umP1_back", r;
        MoveL umP2,v200,fine,umStat\WObj:=umHx;
        WaitRob \InPos;
        WaitTime 0.3;
        r:=CRobT(\Tool:=tool0\WObj:=wobj0);
        Put "umHx_umP2_flange", r;
        r:=CRobT(\Tool:=umStat\WObj:=umHx);
        Put "umHx_umP2_back", r;
        MoveAbsJ umHome,v1000,fine,tool0;
    ENDPROC

    PROC Probe()
        ConfJ\Off;
        ConfL\Off;
        Open "HOME:" \File:="ufmecprobe.txt", f \Write;
        UmMoves;
        Close f;
    ENDPROC
ENDMODULE
