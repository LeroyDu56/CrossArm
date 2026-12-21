/PROG  RTSHIFT
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "RtShift";
PROG_SIZE	= 0;
CREATE		= DATE 26-01-01  TIME 00:00:00;
MODIFIED	= DATE 26-01-01  TIME 00:00:00;
FILE_NAME	= ;
VERSION		= 0;
LINE_COUNT	= 18;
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
   1:  !RAPID RelToolRun.RtShift ;
   2:  IF (AR[1]=1) THEN ;
   3:  !l.26 IF Present(Shift) wShift.of ;
   4:  PR[97]=PR[98]    ;
   5:  PR[97,1]=PR[97,1]+1080    ;
   6:  PR[97,2]=PR[97,2]+(-120)    ;
   7:  PR[97,3]=PR[97,3]+640    ;
   8:  UFRAME[2]=PR[97] ;
   9:  ENDIF ;
  10:  UFRAME_NUM=2 ;
  11:  UTOOL_NUM=1 ;
  12:L P[1] 200mm/sec FINE    ;
  13:  UFRAME_NUM=0 ;
  14:  UTOOL_NUM=9 ;
  15:  PR[R[90]]=LPOS    ;
  16:  R[90]=R[90]+1    ;
  17:  UFRAME_NUM=2 ;
  18:  UTOOL_NUM=1 ;
/POS
P[1]{
   GP1:
	UF : 2, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   120.000  mm,	Y =    40.000  mm,	Z =   240.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
/END
