/PROG  TWSET
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "TwSet";
PROG_SIZE	= 0;
CREATE		= DATE 26-01-01  TIME 00:00:00;
MODIFIED	= DATE 26-01-01  TIME 00:00:00;
FILE_NAME	= ;
VERSION		= 0;
LINE_COUNT	= 7;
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
   1:  !RAPID TpWriteProbe.TwSet ;
   2:  R[1:twParts]=R[1:twParts]+1    ;
   3:  R[2:twGap]=R[2:twGap]/3    ;
   4:  F[1]=(F[1]=OFF) ;
   5:  CALL CA_TEXT(1,'y',1) ;
   6:  UTOOL_NUM=1 ;
   7:  PR[99]=LPOS    ;
/POS
/END
