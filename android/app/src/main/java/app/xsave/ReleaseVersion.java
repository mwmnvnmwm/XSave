package app.xsave;

final class ReleaseVersion {
    static int compare(String left,String right){
        if(!left.matches("\\d{1,5}\\.\\d{1,5}\\.\\d{1,5}") || !right.matches("\\d{1,5}\\.\\d{1,5}\\.\\d{1,5}"))throw new IllegalArgumentException("无效版本号");
        String[] a=left.split("\\."),b=right.split("\\.");
        for(int i=0;i<3;i++){int result=Integer.compare(Integer.parseInt(a[i]),Integer.parseInt(b[i]));if(result!=0)return result;}
        return 0;
    }
}
