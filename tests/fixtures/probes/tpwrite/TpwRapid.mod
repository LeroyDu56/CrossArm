MODULE TpwRapid
    ! CrossArm - TPWrite probe, RAPID side: see tools/make_tpwrite_probe.py.
    PROC Probe()
        VAR iodev f;
        VAR num third;
        third:=1/3;
        Open "HOME:" \File:="crossarm_tpw.txt", f \Write;
        Write f, "n01 " \Num:=13;
        Write f, "n02 " \Num:=-2.5;
        Write f, "n03 " \Num:=3.14159265;
        Write f, "n04 " \Num:=third;
        Write f, "n05 " \Num:=123456.7;
        Write f, "n06 " \Num:=1234567;
        Write f, "n07 " \Num:=-0.3;
        Write f, "n08 " \Num:=0.1+0.2;
        Write f, "n09 " \Num:=99.99999;
        Write f, "n10 " \Num:=0.0000123;
        Write f, "n11 " \Num:=12345678.9;
        Write f, "n12 " \Num:=0;
        Write f, "b01 " \Bool:=TRUE;
        Write f, "b02 " \Bool:=FALSE;
        Write f, "p01 " \Pos:=[1817.3,905.17,-879.11];
        Write f, "p02 " \Pos:=[0.333333333,-2,1234567.8];
        Write f, "o01 " \Orient:=[0.96592583,0,0.25881905,0];
        Write f, "o02 " \Orient:=[1,0,0,0];
        Write f, "d01 " \Dnum:=4294967295;
        Write f, "d02 " \Dnum:=1.23456789012;
        Write f, "s01 " + NumToStr(3.14159,2);
        Write f, "s02 " + NumToStr(2.5,0);
        Write f, "s03 " + NumToStr(-2.5,0);
        Write f, "s04 " + NumToStr(-0.5,1);
        Write f, "s05 " + NumToStr(13,2);
        Write f, "s06 " + NumToStr(0.125,2);
        Write f, "s07 " + ValToStr(third);
        Write f, "s08 " + ValToStr(TRUE);
        Write f, "s09 " + NumToStr(1.005,2);
        Write f, "s10 " + NumToStr(1234567.89,1);
        Close f;
    ENDPROC
ENDMODULE
