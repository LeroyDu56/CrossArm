/PROG  RTWITH
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "RtWith";
PROG_SIZE	= 0;
CREATE		= DATE 26-01-01  TIME 00:00:00;
MODIFIED	= DATE 26-01-01  TIME 00:00:00;
FILE_NAME	= ;
VERSION		= 0;
LINE_COUNT	= 17;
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
   1:  !RAPID RelToolRun.RtWith ;
   2:  PR[99]=PR[94]    ;
   3:  PR[99,1]=AR[2]    ;
   4:  PR[99,2]=0    ;
   5:  PR[99,3]=(-10)    ;
   6:  PR[99,4]=0    ;
   7:  PR[99,5]=0    ;
   8:  PR[99,6]=0    ;
   9:  UFRAME_NUM=1 ;
  10:  UTOOL_NUM=AR[1] ;
  11:L PR[94] 200mm/sec FINE Tool_Offset,PR[99]    ;
  12:  UFRAME_NUM=0 ;
  13:  UTOOL_NUM=9 ;
  14:  PR[R[90]]=LPOS    ;
  15:  R[90]=R[90]+1    ;
  16:  UFRAME_NUM=1 ;
  17:  UTOOL_NUM=AR[1] ;
/POS
/END
