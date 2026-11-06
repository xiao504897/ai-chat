# ai-chat

#### 介绍
我的练习项目

#### 软件架构
软件架构说明
mkdir -p app
touch app/__init__.py
touch app/config.py
touch app/models.py
touch app/exceptions.py
touch app/llm_client.py
touch app/chat_service.py
touch app/cli.py
touch .env.example

#### 安装教程

1.  xxxx
2.  xxxx
3.  xxxx

#### 使用说明

1. 确认环境
```
python --version

git --version
```
第二步：配置git
```
git config --global user.name "your name"
git config --global user.email "your email"
```



#### 参与贡献

1.  Fork 本仓库
2.  新建 Feat_xxx 分支
3.  提交代码
4.  新建 Pull Request


#### 特技

1.  使用 Readme\_XXX.md 来支持不同的语言，例如 Readme\_en.md, Readme\_zh.md
2.  Gitee 官方博客 [blog.gitee.com](https://blog.gitee.com)
3.  你可以 [https://gitee.com/explore](https://gitee.com/explore) 这个地址来了解 Gitee 上的优秀开源项目
4.  [GVP](https://gitee.com/gvp) 全称是 Gitee 最有价值开源项目，是综合评定出的优秀开源项目
5.  Gitee 官方提供的使用手册 [https://gitee.com/help](https://gitee.com/help)
6.  Gitee 封面人物是一档用来展示 Gitee 会员风采的栏目 [https://gitee.com/gitee-stars/](https://gitee.com/gitee-stars/)

## 261104
了解到流式输出和非流式输出的区别，
'''
response.choices[0].message.content

流式输出：
for chunk in response:
    print(chunk.choices[0].delta.content, end="")
'''
