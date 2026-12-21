/PROG  RTDOWN
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "RtDown";
PROG_SIZE	= 0;
CREATE		= DATE 26-01-01  TIME 00:00:00;
MODIFIED	= DATE 26-01-01  TIME 00:00:00;
FILE_NAME	= ;
VERSION		= 0;
LINE_COUNT	= 12;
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
   1:  !RAPID RelToolRun.RtDown ;
   2:  PR[96]=P[1]    ;
   3:  PR[96,3]=PR[96,3]+PR[95,3]    ;
   4:  UFRAME_NUM=1 ;
   5:  UTOOL_NUM=1 ;
   6:L PR[96] 200mm/sec FINE    ;
   7:  UFRAME_NUM=0 ;
   8:  UTOOL_NUM=9 ;
   9:  PR[R[90]]=LPOS    ;
  10:  R[90]=R[90]+1    ;
  11:  UFRAME_NUM=1 ;
  12:  UTOOL_NUM=1 ;
/POS
P[1]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =    20.000  mm,	Z =   250.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
/END
