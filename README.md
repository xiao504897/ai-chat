# ai-chat

#### 介绍
我的练习项目

#安装步骤

#.env配置说明

#运行示例

#目录结构说明
```mermaid
flowchart LR
    subgraph Client_Layer["客户端层"]
        CLI["CLI (Typer)"]
    end

    subgraph Service_Layer["服务层"]
        CS["ChatService<br/>多轮会话 · 流式处理"]
    end

    subgraph Foundation_Layer["基础层"]
        LC["LLMClient<br/>重试 · 异常封装"]
        CFG["配置 (Pydantic)"]
    end

    subgraph External["外部"]
        API[("DeepSeek API")]
    end

    CLI -- "用户输入" --> CS
    CS -- "格式化消息" --> LC
    LC -- "HTTP 请求" --> API
    API -- "流式/非流式响应" --> LC
    LC -- "解析后的结果" --> CS
    CS -- "回复/Token统计" --> CLI

    CFG -. "读取" .-> LC
```


#### 特技

1.  使用 Readme\_XXX.md 来支持不同的语言，例如 Readme\_en.md, Readme\_zh.md
2.  Gitee 官方博客 [blog.gitee.com](https://blog.gitee.com)
3.  你可以 [https://gitee.com/explore](https://gitee.com/explore) 这个地址来了解 Gitee 上的优秀开源项目
4.  [GVP](https://gitee.com/gvp) 全称是 Gitee 最有价值开源项目，是综合评定出的优秀开源项目
5.  Gitee 官方提供的使用手册 [https://gitee.com/help](https://gitee.com/help)
6.  Gitee 封面人物是一档用来展示 Gitee 会员风采的栏目 [https://gitee.com/gitee-stars/](https://gitee.com/gitee-stars/)


