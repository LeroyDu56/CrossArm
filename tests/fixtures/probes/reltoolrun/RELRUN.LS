/PROG  RELRUN
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "RelRun";
PROG_SIZE	= 0;
CREATE		= DATE 26-01-01  TIME 00:00:00;
MODIFIED	= DATE 26-01-01  TIME 00:00:00;
FILE_NAME	= ;
VERSION		= 0;
LINE_COUNT	= 71;
MEMORY_SIZE	= 0;
PROTECT		= READ_WRITE;
TCD:  STACK_SIZE	= 0,
      TASK_PRIORITY	= 50,
      TIME_SLICE	= 0,
      BUSY_LAMP_OFF	= 0,
      ABORT_REQUEST	= 0,
      PAUSE_REQUEST	= 0;
DEFAULT_GROUP	= 1,*,*,*,*;
CONTROL_CODE	= 00000000 00000000;
/MN
   1:  !RAPID RelToolRun.RelRun ;
   2:  CALL RTSET    ;
   3:  FOR R[3:i]=1 TO 3 ;
   4:  PR[99]=P[1]    ;
   5:  R[4:Calc1]=R[3:i]*15    ;
   6:  PR[99,1]=R[4:Calc1]    ;
   7:  PR[99,2]=0    ;
   8:  R[4:Calc1]=(-20)-R[1:nDepth]    ;
   9:  PR[99,3]=R[4:Calc1]    ;
  10:  PR[99,4]=0    ;
  11:  PR[99,5]=0    ;
  12:  PR[99,6]=0    ;
  13:  UFRAME_NUM=1 ;
  14:  UTOOL_NUM=1 ;
  15:L P[1] 200mm/sec FINE Tool_Offset,PR[99]    ;
  16:  UFRAME_NUM=0 ;
  17:  UTOOL_NUM=9 ;
  18:  PR[R[90]]=LPOS    ;
  19:  R[90]=R[90]+1    ;
  20:  UFRAME_NUM=1 ;
  21:  UTOOL_NUM=1 ;
  22:  PR[99]=P[1]    ;
  23:  PR[99,1]=R[2:nSide]    ;
  24:  R[4:Calc1]=R[3:i]*10    ;
  25:  PR[99,2]=R[4:Calc1]    ;
  26:  PR[99,3]=R[1:nDepth]*(-1)    ;
  27:  PR[99,4]=0    ;
  28:  PR[99,5]=0    ;
  29:  PR[99,6]=25    ;
  30:L P[1] 200mm/sec FINE Tool_Offset,PR[99]    ;
  31:  UFRAME_NUM=0 ;
  32:  UTOOL_NUM=9 ;
  33:  PR[R[90]]=LPOS    ;
  34:  R[90]=R[90]+1    ;
  35:  UFRAME_NUM=1 ;
  36:  UTOOL_NUM=1 ;
  37:  PR[99]=P[2]    ;
  38:  PR[99,1]=0    ;
  39:  R[4:Calc1]=R[3:i]*(-1)    ;
  40:  R[4:Calc1]=R[4:Calc1]*5    ;
  41:  PR[99,2]=R[4:Calc1]    ;
  42:  R[4:Calc1]=R[1:nDepth]-30    ;
  43:  PR[99,3]=R[4:Calc1]    ;
  44:  PR[99,4]=5.235    ;
  45:  PR[99,5]=(-4.961)    ;
  46:  PR[99,6]=9.563    ;
  47:J P[2] 22% FINE Tool_Offset,PR[99]    ;
  48:  UFRAME_NUM=0 ;
  49:  UTOOL_NUM=9 ;
  50:  PR[R[90]]=LPOS    ;
  51:  R[90]=R[90]+1    ;
  52:  UFRAME_NUM=1 ;
  53:  UTOOL_NUM=1 ;
  54:  ENDFOR ;
  55:  CALL RTWITH(1,8) ;
  56:  CALL RTSHIFT(0) ;
  57:  PR[98,1]=10    ;
  58:  PR[98,2]=(-20)    ;
  59:  PR[98,3]=5    ;
  60:  PR[98,4]=0    ;
  61:  PR[98,5]=0    ;
  62:  PR[98,6]=10    ;
  63:  CALL RTSHIFT(1) ;
  64:  CALL RTSHIFT(0) ;
  65:  PR[95,1]=0    ;
  66:  PR[95,2]=0    ;
  67:  PR[95,3]=5    ;
  68:  PR[95,4]=0    ;
  69:  PR[95,5]=0    ;
  70:  PR[95,6]=0    ;
  71:  CALL RTDOWN    ;
/POS
P[1]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =    20.000  mm,	Z =   250.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[2]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   180.000  mm,	Y =   120.000  mm,	Z =   250.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
/END
