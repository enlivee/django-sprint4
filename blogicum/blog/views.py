from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post


def filtered_select_posts(posts):
    return posts.filter(
        Q(category__is_published=True) | Q(category__isnull=True),
        is_published=True, pub_date__lte=now())


def listing(request, posts, template, **context):
    posts = posts.select_related('author', 'category', 'location').annotate(
        comment_count=Count('comments')).order_by('-pub_date')
    context['page_obj'] = Paginator(posts, 10).get_page(request.GET.get('page'))
    return render(request, template, context)


def index(request):
    return listing(request, filtered_select_posts(Post.objects), 'blog/index.html')


def category_posts(request, category_slug):
    category = get_object_or_404(Category, slug=category_slug, is_published=True)
    return listing(request, filtered_select_posts(category.posts),
                   'blog/category.html', category=category)


def profile(request, username):
    user = get_object_or_404(get_user_model(), username=username)
    posts = user.posts.all()
    if request.user != user:
        posts = filtered_select_posts(posts)
    return listing(request, posts, 'blog/profile.html', profile=user)


def visible_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return get_object_or_404(filtered_select_posts(Post.objects), pk=post_id)
    return post


def post_detail(request, post_id):
    post = visible_post(request, post_id)
    return render(request, 'blog/detail.html', {
        'post': post, 'form': CommentForm(),
        'comments': post.comments.select_related('author')})


@login_required
def create_post(request):
    form = PostForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    return change_post(request, post_id)


@login_required
def delete_post(request, post_id):
    return change_post(request, post_id, deleting=True)


def change_post(request, post_id, deleting=False):
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', post_id=post_id)
    form = PostForm(
        request.POST if request.method == 'POST' and not deleting else None,
        request.FILES or None, instance=post)
    if request.method == 'POST':
        if deleting:
            post.delete()
            return redirect('blog:profile', username=request.user.username)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/create.html', {
        'form': form, 'is_edit': not deleting, 'is_delete': deleting})


@login_required
def edit_profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


@login_required
def add_comment(request, post_id):
    post = visible_post(request, post_id)
    form = CommentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
    elif request.method == 'POST':
        return render(request, 'blog/detail.html', {
            'post': post, 'form': form,
            'comments': post.comments.select_related('author')})
    return redirect('blog:post_detail', post_id=post_id)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id,
                                author=request.user)
    form = CommentForm(request.POST or None, instance=comment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'form': form, 'comment': comment, 'is_edit': True})


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id,
                                author=request.user)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment, 'is_delete': True})
