/PROG  TWOVER
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "TwOver";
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
   1:  !RAPID TpWriteProbe.TwOver ;
   2:  IF (R[1:twParts]>250) THEN ;
   3:  R[3:Calc1]=1    ;
   4:  ELSE ;
   5:  R[3:Calc1]=0    ;
   6:  ENDIF ;
   7:  CALL CA_TPWRITE(1,11,'Over: ',R[3]) ;
/POS
/END
