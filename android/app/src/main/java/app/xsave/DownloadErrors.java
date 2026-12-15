package app.xsave;

import java.util.List;
import java.util.Locale;

final class DownloadErrors {
    enum Kind { STORAGE, RATE_LIMIT, NETWORK, AUTH_API, LOGIN_REQUIRED, FORBIDDEN, NOT_FOUND, NO_VIDEO, UNKNOWN }
    private DownloadErrors(){}
    static boolean xiaohongshuLinkError(String detail) {
        String text=detail==null?"":detail.toLowerCase(Locale.ROOT);
        return has(text,"initial state","captcha","security verification","/login","unsupported url","403","404","no video","no formats");
    }
    static Kind classify(String detail){
        String m=detail==null?"":detail.toLowerCase(Locale.ROOT);
        if(has(m,"no space left on device","enospc","disk full","空间不足"))return Kind.STORAGE;
        if(has(m,"http error 429","too many requests","rate-limit","rate limit"))return Kind.RATE_LIMIT;
        if(has(m,"timed out","timeout","connection reset","connection refused","network is unreachable",
            "unable to resolve host","failed to resolve host","could not resolve host","getaddrinfo failed","name resolution","name or service not known",
            "failed to establish a new connection","certificate verify failed","sslhandshakeexception"))return Kind.NETWORK;
        if(has(m,"could not authenticate you","invalid guest token","invalid bearer token"))return Kind.AUTH_API;
        if(has(m,"login required","log in","sign in","requires login","requires authentication",
            "logged in","logged-in","private tweet","protected tweet","protected account",
            "not authorized to see","age-restricted","age restricted","age verification","age-restriction"))return Kind.LOGIN_REQUIRED;
        if(has(m,"http error 403","403 forbidden","status code: 403"))return Kind.FORBIDDEN;
        if(has(m,"http error 404","tweet not found","tweet has been deleted","deleted tweet","tweet does not exist"))return Kind.NOT_FOUND;
        if(has(m,"no video","没有可下载的视频"))return Kind.NO_VIDEO;
        return Kind.UNKNOWN;
    }
    private static boolean has(String m,String... fragments){
        for(String fragment:fragments)if(m.contains(fragment))return true;
        return false;
    }
    static String friendly(String detail){
        switch(classify(detail)){
            case STORAGE:return "手机存储空间不足，请清理后重试";
            case RATE_LIMIT:return "平台暂时限制了请求频率，请稍后重试";
            case NETWORK:return "网络连接失败，请确认手机可访问对应视频平台 后重试";
            case AUTH_API:return "X 接口身份校验失败，请更新解析引擎或查看失败详情";
            case LOGIN_REQUIRED:return "视频要求登录或有可见性限制；当前应用使用匿名访问";
            case FORBIDDEN:return "平台拒绝了这次请求（403），请查看失败详情确认原因";
            case NOT_FOUND:return "当前接口未返回内容（404），不一定已删除；也可能是可见性限制或接口暂时不可用";
            case NO_VIDEO:return "当前接口未返回视频，请检查链接或更新解析引擎";
            default:return "下载失败，请重试或更新解析引擎；点失败详情查看原因";
        }
    }
    static String attempt(int index,String stage,Exception error){
        String raw=error.getMessage()==null?error.getClass().getSimpleName():error.getMessage();
        if(raw.length()>2200)raw=raw.substring(raw.length()-2200);
        return "尝试 "+(index+1)+" · "+(index==0?"默认接口":index==1?"Syndication 备用接口":index==2?"FxTwitter 备用解析":"VxTwitter 备用解析")+" · "+stage+"\n"+raw;
    }
    static String combined(List<String> attempts){
        return String.join("\n\n",attempts);
    }
    static final class AttemptsFailed extends Exception {
        final String details;
        AttemptsFailed(Exception last,List<String> attempts){
            super(last.getMessage(),last);details=combined(attempts);
        }
    }
}


